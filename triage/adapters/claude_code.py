"""Claude Code。走命令行，不碰它的内部。

关键认知：它是「外包工」，不是「函数」。
每次调用要 3~10 秒启动，上下文独立，你看不见它内部干了什么。
所以只适合派「一整块任务」，别拿它读一个文件。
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
    """判断 Claude Code 到底登录了没有。

    只检查可执行文件存在是不够的——装了但没登录，一样跑不了。
    这个区别很重要：doctor 说"可用"而实际跑不了，用户会以为是自己写错了。
    """
    if os.getenv("ANTHROPIC_API_KEY") or os.getenv("ANTHROPIC_AUTH_TOKEN"):
        return True
    cred = Path.home() / ".claude" / ".credentials.json"
    if cred.exists() and cred.stat().st_size > 0:
        return True
    cfg = Path.home() / ".claude.json"
    if not cfg.exists():
        return False
    try:
        data = json.loads(cfg.read_text(encoding="utf-8", errors="replace"))
    except Exception:
        return False
    if not isinstance(data, dict):
        return False
    return bool(data.get("oauthAccount") or data.get("accessToken") or data.get("apiKey"))


class ClaudeCodeAdapter:
    name = "claude-code"
    capabilities = frozenset({"text", "code", "repo", "long_context", "edit"})
    unit_cost_usd = 0.05  # 比 API 调用贵一个量级，router 排序时会吃亏

    def available(self) -> tuple[bool, str]:
        exe = shutil.which("claude")
        if not exe:
            return False, "找不到 claude 命令（没装或不在 PATH 上）"
        if not _has_login():
            return False, "命令在，但没登录（先运行一次 claude 完成登录）"
        return True, exe

    def run(self, handoff: Handoff, timeout_s: int) -> RunResult:
        exe = shutil.which("claude")
        if not exe:
            raise AdapterUnavailable("找不到 claude 命令")

        cmd = [
            exe, "-p", handoff.intent,
            "--output-format", "json",
            "--permission-mode", "acceptEdits",
        ]
        t0 = time.perf_counter()
        try:
            proc = subprocess.run(
                cmd,
                cwd=os.getcwd(),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout_s,
            )
        except subprocess.TimeoutExpired as e:
            raise AdapterUnavailable(f"超时（{timeout_s}s）") from e

        latency = int((time.perf_counter() - t0) * 1000)
        text, cost, usage = _parse_json_output(proc.stdout)

        return RunResult(
            ok=proc.returncode == 0,
            text=text or proc.stdout,
            exit_code=proc.returncode,
            usage_in=usage.get("input_tokens", 0),
            usage_out=usage.get("output_tokens", 0),
            cost_usd=cost,
            latency_ms=latency,
            meta={"cmd": cmd[:1] + ["..."], "stderr": proc.stderr[-2000:]},
        )


def _parse_json_output(stdout: str) -> tuple[str, float, dict]:
    """Claude Code 的 --output-format json 返回一个 JSON 对象。

    这里必须写得非常宽容：字段名会随版本变，解析失败也必须能退回原文。
    """
    raw = stdout.strip()
    if not raw:
        return "", 0.0, {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        # 可能是多行 JSON（stream-json），取最后一个能解析的行
        for line in reversed(raw.splitlines()):
            line = line.strip()
            if not line.startswith("{"):
                continue
            try:
                data = json.loads(line)
                break
            except json.JSONDecodeError:
                continue
        else:
            return raw, 0.0, {}

    if not isinstance(data, dict):
        return raw, 0.0, {}

    text = data.get("result") or data.get("text") or ""
    cost = float(data.get("total_cost_usd") or data.get("cost_usd") or 0.0)
    usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
    return str(text), cost, usage
