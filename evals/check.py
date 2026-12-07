"""检查评测集是否符合要求。

用法：
    python evals/check.py
    python evals/check.py evals/tasks/mine.jsonl
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

REQUIRED = ("id", "prompt", "kind", "rubric")
KNOWN_KINDS = {
    "mock", "sensitive", "repo_refactor", "single_file_patch",
    "multimodal_long", "bulk_zh", "translate", "general",
}


def main(path: str = "evals/tasks/mine.jsonl") -> int:
    p = Path(path)
    if not p.exists():
        print(f"找不到文件: {p}")
        return 2

    rows, problems = [], []
    for i, line in enumerate(p.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
        except json.JSONDecodeError as e:
            problems.append(f"第 {i} 行不是合法 JSON：{e}")
            continue
        missing = [k for k in REQUIRED if not r.get(k)]
        if missing:
            problems.append(f"第 {i} 行缺字段：{', '.join(missing)}")
        if r.get("kind") and r["kind"] not in KNOWN_KINDS:
            problems.append(f"第 {i} 行 kind 不认识：{r['kind']}（见 triage kinds）")
        rows.append(r)

    ids = [r.get("id") for r in rows]
    dup = [k for k, v in Counter(ids).items() if v > 1]
    if dup:
        problems.append(f"id 重复：{', '.join(map(str, dup))}")

    print(f"文件    : {p}")
    print(f"任务数  : {len(rows)}")
    print(f"类型分布: {dict(Counter(r.get('kind') for r in rows))}")

    kinds_used = len({r.get("kind") for r in rows})
    print(f"类型覆盖: {kinds_used} 种")

    if len(rows) < 20:
        print(f"\n⚠️  还差 {20 - len(rows)} 条。目标 20 条。")
    if kinds_used < 3:
        print("⚠️  类型少于 3 种，路由逻辑测不全。建议补 bulk_zh / translate / sensitive。")

    if problems:
        print(f"\n❌ 发现 {len(problems)} 个问题：")
        for x in problems:
            print("   -", x)
        return 1

    print("\n✅ 格式全部正确。")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
