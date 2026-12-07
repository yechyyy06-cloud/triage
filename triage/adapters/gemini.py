"""Gemini。走官方 OpenAI 兼容层，所以代码和豆包几乎一样。

这就是「抽象成立」的证据：换一个国际模型，只改 base_url 和 key 的环境变量名。
它是一个超长上下文的备胎——PDF、整本论文、视频，都往这儿送。
"""

from __future__ import annotations

import os
import time

from ..core.messages import build_user_content
from ..core.types import Handoff, RunResult

DEFAULT_BASE = "https://generativelanguage.googleapis.com/v1beta/openai"


class GeminiAdapter:
    name = "gemini"
    capabilities = frozenset({"text", "long_context", "vision", "video", "pdf"})
    unit_cost_usd = 0.01

    def available(self) -> tuple[bool, str]:
        if not os.getenv("GEMINI_API_KEY"):
            return False, "缺环境变量 GEMINI_API_KEY"
        try:
            import openai  # noqa: F401
        except ImportError:
            return False, "缺 openai 库（pip install openai）"
        return True, "ok"

    def run(self, handoff: Handoff, timeout_s: int) -> RunResult:
        from openai import OpenAI

        model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
        client = OpenAI(
            base_url=os.getenv("GEMINI_BASE_URL", DEFAULT_BASE),
            api_key=os.environ["GEMINI_API_KEY"],
            timeout=min(timeout_s, 120),  # API 调用 120 秒没回就算废了
            max_retries=0,  # 不重试：否则 503 会静默重试好几分钟
        )
        t0 = time.perf_counter()
        resp = client.chat.completions.create(
            model=model,
            messages=[{
                "role": "user",
                "content": build_user_content(handoff.intent, handoff.images),
            }],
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
            cost_usd=0.01,
            latency_ms=latency,
            meta={"model": model, "provider": "google-gemini-openai-compat"},
        )
