"""Codex CLI。走 `codex exec` 非交互模式。

它的强项是「单点改动 + 沙箱里跑测试」，快、便宜、不啰嗦。
弱项是全局视野——大的跨文件重构别给它。
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from pathlib import Path

from ..core.adapter import AdapterUnavailable
from ..core.types import Handoff, RunResult


def _has_login() -> bool:
    """Codex 的登录凭证在 ~/.codex/auth.json。文件不存在 = 没登录。"""
    if os.getenv("OPENAI_API_KEY"):
        return True
    auth = Path.home() / ".codex" / "auth.json"
    if not auth.exists() or auth.stat().st_size == 0:
        return False
    try:
        data = json.loads(auth.read_text(encoding="utf-8", errors="replace"))
    except Exception:
        return True  # 有内容但解析不了，保守认为已登录，让 run() 去报具体错
    return bool(data)


class CodexAdapter:
    name = "codex"
    capabilities = frozenset({"text", "code", "edit", "sandbox", "test"})
    unit_cost_usd = 0.02

    def available(self) -> tuple[bool, str]:
        exe = shutil.which("codex")
        if not exe:
            return False, "找不到 codex 命令（没装或不在 PATH 上）"
        if not _has_login():
            return False, "命令在，但没登录（先运行一次 codex 完成登录）"
        return True, exe

    def run(self, handoff: Handoff, timeout_s: int) -> RunResult:
        exe = shutil.which("codex")
        if not exe:
            raise AdapterUnavailable("找不到 codex 命令")

        cmd = [exe, "exec", handoff.intent, "--sandbox", "workspace-write"]
        t0 = time.perf_counter()
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout_s,
            )
        except subprocess.TimeoutExpired as e:
            raise AdapterUnavailable(f"超时（{timeout_s}s）") from e

        latency = int((time.perf_counter() - t0) * 1000)
        return RunResult(
            ok=proc.returncode == 0,
            text=proc.stdout,
            exit_code=proc.returncode,
            cost_usd=0.0,  # codex 自报成本不稳定，先记 0，靠 CLI 账单对
            latency_ms=latency,
            meta={"cmd": cmd[:2] + ["..."], "stderr": proc.stderr[-2000:]},
        )
