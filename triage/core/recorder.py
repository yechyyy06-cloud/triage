"""记录器：把每一次运行变成可追溯的文件。

设计原则只有一条：原始输出原样落盘，解析结果另存。
因为解析逻辑会写错，而原始输出不会。
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

# 落盘前扫一遍，防止密钥不小心写进 trace
_SECRET_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9_\-]{10,}"),
    re.compile(r"(ARK_API_KEY|GEMINI_API_KEY|OPENAI_API_KEY|ANTHROPIC_API_KEY)\s*=\s*\S+"),
]


def scrub(text: str) -> str:
    """把看着像密钥的东西替换掉。宁可误杀，不可漏网。"""
    for pat in _SECRET_PATTERNS:
        text = pat.sub("***REDACTED***", text)
    return text


class Recorder:
    """目录结构：

    runs/
    ├── index.jsonl          <- 所有运行的一行摘要，直接 pandas 读
    └── r-2026.../           <- 每一次运行一个目录
        ├── record.json      <- 这次的完整记录
        └── traces/
            ├── handoff.json
            ├── raw.stdout
            └── raw.stderr
    """

    def __init__(self, root: str | Path = "runs") -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.index = self.root / "index.jsonl"

    def begin(self, run_id: str) -> Path:
        run_dir = self.root / run_id
        (run_dir / "traces").mkdir(parents=True, exist_ok=True)
        return run_dir

    def write_trace(self, run_dir: Path, name: str, content: str) -> str:
        path = run_dir / "traces" / name
        path.write_text(scrub(content), encoding="utf-8")
        return str(path)

    def write_json(self, run_dir: Path, name: str, data: Any) -> str:
        path = run_dir / name
        path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return str(path)

    def append(self, record: dict[str, Any]) -> None:
        line = json.dumps(record, ensure_ascii=False)
        with self.index.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
