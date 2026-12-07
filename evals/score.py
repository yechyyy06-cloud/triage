"""按 rubric 给每条输出打 0/1/2 分。

用法：
    python evals/score.py --policy all_doubao
    python evals/score.py --policy all_gemini
    python evals/score.py --summary          # 看已经打过的分

评分标准（统一，别改）：
    2 = 完全满足 rubric
    1 = 部分满足，或需要小改
    0 = 不满足 / 跑题 / 编造

打完的分存在 evals/scores.jsonl，一行一条，可以随时中断再续。
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TASKS = ROOT / "evals/tasks/mine.jsonl"
RUNS = ROOT / "runs/index.jsonl"
SCORES = ROOT / "evals/scores.jsonl"


def load_jsonl(p: Path) -> list[dict]:
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--policy", help="只给某个策略的运行打分")
    ap.add_argument("--summary", action="store_true", help="只汇总，不评分")
    ap.add_argument("--force", action="store_true", help="任务没有输入材料也强行打分")
    args = ap.parse_args()

    tasks = {t["id"]: t for t in load_jsonl(TASKS)}
    runs = load_jsonl(RUNS)
    scores = load_jsonl(SCORES)
    done = {s["run_id"] for s in scores}

    if args.summary or not args.policy:
        if not scores:
            print("还没有任何评分。")
            print("\n可打分的策略（用 --policy 指定）：")
            pols = sorted({r.get("policy") for r in runs
                           if r.get("policy") and r.get("ok")})
            for p in pols:
                n = sum(1 for r in runs if r.get("policy") == p and r.get("ok"))
                print(f"  {p:<16}{n} 条")
            print("\n例如：python evals/score.py --policy doubao_nothink")
            return 1
        by_policy: dict[str, list[int]] = defaultdict(list)
        run_index = {r["run_id"]: r for r in runs}
        for s in scores:
            r = run_index.get(s["run_id"])
            if r:
                by_policy[r.get("policy") or "-"].append(s["score"])
        print("| 策略 | 已评 | 均分 | 2分 | 1分 | 0分 |")
        print("|---|---|---|---|---|---|")
        for p, ss in sorted(by_policy.items()):
            print(f"| {p} | {len(ss)} | {sum(ss)/len(ss):.2f} | "
                  f"{ss.count(2)} | {ss.count(1)} | {ss.count(0)} |")
        return 0

    todo = [r for r in runs
            if r.get("policy") == args.policy and r.get("ok") and r["run_id"] not in done]
    if not todo:
        print(f"策略 {args.policy} 没有待评分的成功记录。")
        return 0

    # 护栏：任务如果没有输入材料，模型只能回"请提供材料"，
    # 给这种回答打分是在测它多会推诿，不是测能力。
    no_material = [
        r for r in todo
        if not (tasks.get(r.get("task_id", "")) or {}).get("input")
    ]
    if no_material and not args.force:
        print(f"⚠️  这批记录里有 {len(no_material)}/{len(todo)} 条任务没有输入材料。")
        print("   模型只会回答「请提供材料」，打分没有意义。")
        print(f"   换一个有材料的数据集，或加 --force 强行继续。")
        print()
        print("   当前有材料的任务：")
        have = sorted(k for k, v in tasks.items() if v.get("input"))
        print("   " + ", ".join(have))
        return 1

    print(f"待评分 {len(todo)} 条。输入 2/1/0 打分，s 跳过，q 退出。\n")
    for i, r in enumerate(todo, 1):
        t = tasks.get(r.get("task_id", "")) or {}
        print("=" * 70)
        print(f"[{i}/{len(todo)}] {t.get('id', '?')}  ({r.get('kind')})")
        print(f"rubric : {t.get('rubric', '(找不到对应任务)')}")
        print("-" * 70)
        text = (r.get("text") or "").strip()
        print(text[:1200] + ("\n...(截断)" if len(text) > 1200 else ""))
        print("-" * 70)
        while True:
            ans = input("打分 [2/1/0/s/q]: ").strip().lower()
            if ans == "q":
                print("已保存当前进度。")
                return 0
            if ans == "s":
                break
            if ans in ("2", "1", "0"):
                rec = {"run_id": r["run_id"], "eval_id": t.get("id"),
                       "score": int(ans), "policy": r.get("policy")}
                with SCORES.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                break
            print("  只能输入 2 / 1 / 0 / s / q")
    print("\n全部打完。看汇总：python evals/score.py --summary")
    return 0


if __name__ == "__main__":
    sys.exit(main())
