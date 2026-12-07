"""Ollama 本地模型。走它的 OpenAI 兼容接口（http://127.0.0.1:11434/v1）。

它和前面三个后端的最大区别不是"弱"，是"数据不出这台机器"。
所以在路由表里它独占 sensitive 这一类——那些不能交给任何厂商的活。

注意 available() 的判断做得比较细，分三种情况报错，
因为"服务没起"和"模型没下"是两件完全不同的事，混在一起会浪费你半小时。
"""

from __future__ import annotations

import json
import os
import socket
import time
import urllib.request

from ..core.types import Handoff, RunResult

DEFAULT_HOST = "http://127.0.0.1:11434"


class OllamaAdapter:
    name = "ollama"
    capabilities = frozenset({"text", "local", "private", "cheap"})
    unit_cost_usd = 0.0

    @property
    def model(self) -> str:
        return os.getenv("OLLAMA_MODEL", "qwen2.5:0.5b")

    @property
    def host(self) -> str:
        return os.getenv("OLLAMA_HOST", DEFAULT_HOST).rstrip("/")

    def _installed_models(self) -> list[str] | None:
        """返回已下载的模型名；连不上服务就返回 None。"""
        try:
            with urllib.request.urlopen(f"{self.host}/api/tags", timeout=1.5) as r:
                data = json.load(r)
        except Exception:
            return None
        return [str(m.get("name", "")) for m in data.get("models", [])]

    def available(self) -> tuple[bool, str]:
        models = self._installed_models()
        if models is None:
            return False, f"Ollama 服务没启动（{self.host} 连不上）"

        want = self.model
        if want in models or f"{want}:latest" in models:
            return True, f"ok（{want}）"

        have = "、".join(models) if models else "无"
        return False, f"服务在跑，但没有模型 {want}（已装: {have}）；运行 ollama pull {want}"

    def run(self, handoff: Handoff, timeout_s: int) -> RunResult:
        from openai import OpenAI

        client = OpenAI(
            base_url=f"{self.host}/v1",
            api_key="ollama",  # 本地服务不校验，但 SDK 要求非空
            timeout=min(timeout_s, 300),  # 本地模型冷启动可能很慢，给宽一点
            max_retries=0,
        )
        t0 = time.perf_counter()
        resp = client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": handoff.intent}],
        )
        latency = int((time.perf_counter() - t0) * 1000)

        text = resp.choices[0].message.content or ""
        usage = getattr(resp, "usage", None)
        return RunResult(
            ok=True,
            text=text,
            exit_code=0,
            usage_in=getattr(usage, "prompt_tokens", 0) or 0,
            usage_out=getattr(usage, "completion_tokens", 0) or 0,
            cost_usd=0.0,
            latency_ms=latency,
            meta={"model": self.model, "provider": "ollama-local"},
        )
