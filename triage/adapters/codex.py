"""Codex CLI。走 `codex exec` 非交互模式。

它的强项是「单点改动 + 沙箱里跑测试」，快、便宜、不啰嗦。
弱项是全局视野——大的跨文件重构别给它。
"""

from __future__ import annotations

import shutil
import subprocess
import time

from ..core.adapter import AdapterUnavailable
from ..core.types import Handoff, RunResult


class CodexAdapter:
    name = "codex"
    capabilities = frozenset({"text", "code", "edit", "sandbox", "test"})
    unit_cost_usd = 0.02

    def available(self) -> tuple[bool, str]:
        exe = shutil.which("codex")
        if not exe:
            return False, "找不到 codex 命令（没装或不在 PATH 上）"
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
