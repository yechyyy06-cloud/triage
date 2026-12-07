"""批量跑评测集，输出一张可粘贴进 README 的表。

用法：
    python evals/run_eval.py --dry-run          # 先看会派给谁，不花钱
    python evals/run_eval.py                    # 真跑（每条约 5~20 秒）
    python evals/run_eval.py --repeat 3         # 每个任务跑 3 次
    python evals/run_eval.py --only sensitive   # 只跑某一类
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from triage.cli import build_registry, _attempt_printer  # noqa: E402
from triage.core.recorder import Recorder  # noqa: E402
from triage.core.router import chain_for, classify  # noqa: E402
from triage.core.runner import dispatch  # noqa: E402
from triage.core.types import Task  # noqa: E402


def compose(t: dict) -> str:
    """把任务指令和输入材料拼成真正发给模型的 prompt。

    没有这一步，模型只能回一句「请提供材料」——那就不是在上评测，是在测它多会推诿。
    """
    prompt = t["prompt"]
    material = (t.get("input") or "").strip()
    if material:
        prompt = f"{prompt}\n\n--- 材料开始 ---\n{material}\n--- 材料结束 ---"
    return prompt


def load_tasks(path: Path) -> list[dict]:
    out = []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tasks", default=str(ROOT / "evals/tasks/mine.jsonl"))
    ap.add_argument("--repeat", type=int, default=1, help="每个任务跑几次（建议 ≥3）")
    ap.add_argument("--policy", default="auto", help="策略名，写进记录用于分组")
    ap.add_argument("--to", default=None, help="强制指定后端（做对照组用），敏感任务会被忽略")
    ap.add_argument("--only", default=None, help="只跑某个 kind")
    ap.add_argument("--skip-kind", default=None, help="跳过某个 kind（如 sensitive）")
    ap.add_argument("--ids", default=None, help="只跑这些 id，逗号分隔：m-001,m-002")
    ap.add_argument("--limit", type=int, default=None, help="只跑前 N 条")
    ap.add_argument("--dry-run", action="store_true", help="只显示路由，不真的调用")
    ap.add_argument("--budget", type=float, default=0.50, help="单条预算上限")
    args = ap.parse_args()

    tasks = load_tasks(Path(args.tasks))
    if args.only:
        tasks = [t for t in tasks if t.get("kind") == args.only]
    if args.skip_kind:
        tasks = [t for t in tasks if t.get("kind") != args.skip_kind]
    if args.ids:
        want = {x.strip() for x in args.ids.split(",") if x.strip()}
        tasks = [t for t in tasks if t["id"] in want]
        missing = want - {t["id"] for t in tasks}
        if missing:
            print(f"警告：这些 id 没找到：{', '.join(sorted(missing))}", file=sys.stderr)
    if args.limit:
        tasks = tasks[: args.limit]
    if not tasks:
        print("没有任务可跑。")
        return 1

    # ---- dry run：只显示会派给谁 ----
    if args.dry_run:
        print(f"{'id':<8}{'kind':<18}{'候选链'}")
        print("-" * 70)
        degraded = 0
        for t in tasks:
            task = Task(prompt=compose(t), kind=t.get("kind", "general"),
                        task_id=t["id"], tags=t.get("tags") or [],
                        budget_usd=args.budget)
            kind = classify(task)
            chain = chain_for(task)
            if len(chain) == 1:
                degraded += 1
            print(f"{t['id']:<8}{kind:<18}{' > '.join(chain)}")
        print("-" * 70)
        print(f"共 {len(tasks)} 条，其中 {degraded} 条没有备选后端（失败即失败）")
        print("确认无误后去掉 --dry-run 真跑。")
        return 0

    # ---- 真跑 ----
    reg = build_registry()
    recorder = Recorder(ROOT / "runs")
    t_all = time.time()
    records = []

    for i, t in enumerate(tasks, 1):
        for r in range(args.repeat):
            tag = f" [{r + 1}/{args.repeat}]" if args.repeat > 1 else ""
            print(f"\n[{i}/{len(tasks)}] {t['id']}{tag}  {t['prompt'][:40]}...",
                  file=sys.stderr, flush=True)
            task = Task(prompt=compose(t), kind=t.get("kind", "general"),
                        task_id=t["id"], tags=t.get("tags") or [],
                        budget_usd=args.budget)
            # 安全闸门：任务如果是敏感的，强制指定也无效——必须走路由，只可能落到本地。
            # 这条不能靠"调用方记得"，得写死在执行路径里。
            forced = args.to
            if forced and classify(task) == "sensitive" and forced != "ollama":
                print(f"  ! {t['id']} 是敏感任务，忽略 --to {forced}，强制走本地",
                      file=sys.stderr, flush=True)
                forced = None
            rec = dispatch(task, reg, recorder, policy=args.policy,
                           force=forced, on_attempt=_attempt_printer)
            rec["_eval_id"] = t["id"]
            records.append(rec)

    elapsed = time.time() - t_all

    # ---- 汇总 ----
    ok = [r for r in records if r["ok"]]
    lat = sorted(r["latency_ms"] for r in ok if r["latency_ms"])
    cost = sum(r["cost_usd"] for r in records)

    print("\n" + "=" * 70)
    print(f"总数 {len(records)}   成功 {len(ok)}   失败 {len(records) - len(ok)}"
          f"   总耗时 {elapsed:.0f}s   总成本 ${cost:.4f}")
    if lat:
        print(f"中位耗时 {int(statistics.median(lat))} ms"
              f"   最大 {lat[-1]} ms   最小 {lat[0]} ms")

    by_agent: dict[str, list] = defaultdict(list)
    for r in records:
        by_agent[r["agent"] or "(失败)"].append(r)

    print("\n按后端：")
    print(f"{'后端':<14}{'次数':<6}{'成功率':<9}{'中位耗时':<12}{'成本'}")
    print("-" * 70)
    for agent, rs in sorted(by_agent.items(), key=lambda kv: -len(kv[1])):
        good = [x for x in rs if x["ok"]]
        ls = sorted(x["latency_ms"] for x in good if x["latency_ms"])
        med = int(statistics.median(ls)) if ls else 0
        c = sum(x["cost_usd"] for x in rs)
        print(f"{agent:<14}{len(rs):<6}{len(good)}/{len(rs):<7}{med:<12}{'$' + format(c, '.4f')}")

    # ---- 可粘贴进 README 的 markdown ----
    print("\n" + "-" * 70)
    print("复制下面这段进 README：\n")
    print("| 后端 | 次数 | 成功率 | 中位耗时 | 成本 |")
    print("|---|---|---|---|---|")
    for agent, rs in sorted(by_agent.items(), key=lambda kv: -len(kv[1])):
        good = [x for x in rs if x["ok"]]
        ls = sorted(x["latency_ms"] for x in good if x["latency_ms"])
        med = int(statistics.median(ls)) if ls else 0
        c = sum(x["cost_usd"] for x in rs)
        print(f"| {agent} | {len(rs)} | {len(good)}/{len(rs)} | {med} ms | ${c:.4f} |")

    failures = [r for r in records if not r["ok"]]
    if failures:
        print(f"\n失败 {len(failures)} 条，原因：")
        for r in failures[:10]:
            why = "; ".join(
                f"{a['agent']}: {a.get('skipped') or a.get('error')}"
                for a in r.get("attempts", [])
            )
            print(f"  {r.get('_eval_id')}: {why[:110]}")

    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
