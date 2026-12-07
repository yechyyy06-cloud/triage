"""把 runs/index.jsonl 汇总成对比表。

用法：
    python evals/compare.py                          # 全部策略
    python evals/compare.py --since 2026-12-03T19:20 # 只看某个时间之后的
    python evals/compare.py --ok-only                # 只统计成功的

输出：可直接粘贴进 README 的 markdown 表。
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(path: Path, since: str | None) -> list[dict]:
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        if since and (r.get("started_at") or "") < since:
            continue
        rows.append(r)
    return rows


def stat(rows: list[dict]) -> tuple[int, int, int, float]:
    ok = [r for r in rows if r.get("ok")]
    lat = sorted(int(r.get("latency_ms") or 0) for r in ok if r.get("latency_ms"))
    med = int(statistics.median(lat)) if lat else 0
    cost = sum(float(r.get("cost_usd") or 0) for r in rows)
    return len(rows), len(ok), med, cost


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", default=str(ROOT / "runs/index.jsonl"))
    ap.add_argument("--since", default=None, help="只统计这个时间之后的，如 2026-12-03T19:20")
    ap.add_argument("--ok-only", action="store_true", help="只统计成功的")
    args = ap.parse_args()

    rows = load(Path(args.runs), args.since)
    if args.ok_only:
        rows = [r for r in rows if r.get("ok")]
    if not rows:
        print("没有记录。")
        return 1

    by_policy: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_policy[r.get("policy") or "(未标记)"].append(r)

    print(f"总记录 {len(rows)} 条\n")

    print("## 各组总览\n")
    print("| 策略 | 次数 | 成功率 | 中位耗时 | 总成本 |")
    print("|---|---|---|---|---|")
    for p, rs in sorted(by_policy.items(), key=lambda kv: -len(kv[1])):
        n, ok, med, cost = stat(rs)
        print(f"| {p} | {n} | {ok}/{n} | {med} ms | ${cost:.4f} |")

    # 按 (策略, 类型) 交叉，看"哪类任务在哪个策略下更慢"
    policies = sorted(by_policy)
    by_pk: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for r in rows:
        by_pk[(r.get("policy") or "-", r.get("kind") or "-")].append(r)

    kinds = sorted({k for _, k in by_pk})
    if len(policies) > 1:
        print("\n## 中位耗时：类型 × 策略\n")
        print("| 类型 | " + " | ".join(policies) + " |")
        print("|---" * (len(policies) + 1) + "|")
        for kind in kinds:
            cells = []
            for p in policies:
                rs = by_pk.get((p, kind), [])
                cells.append(f"{stat(rs)[2]} ms" if rs else "-")
            print(f"| {kind} | " + " | ".join(cells) + " |")

    # 失败原因排行
    fails = [r for r in rows if not r.get("ok")]
    if fails:
        reasons: dict[str, int] = defaultdict(int)
        for r in fails:
            for a in r.get("attempts") or []:
                why = a.get("skipped") or a.get("error") or "?"
                reasons[str(why)[:60]] += 1
        print(f"\n## 失败 {len(fails)} 条，原因分布\n")
        for why, n in sorted(reasons.items(), key=lambda kv: -kv[1]):
            print(f"- {n} 次：{why}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
