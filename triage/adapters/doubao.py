"""豆包 / 火山方舟。走 OpenAI 兼容接口。

为什么它排在最前面？便宜 + 中文好 + 吞吐大。
绝大多数「批量、中文、不用改代码」的活都该给它。
"""

from __future__ import annotations

import os
import time

from ..core.messages import build_user_content
from ..core.types import Handoff, RunResult

DEFAULT_BASE = "https://ark.cn-beijing.volces.com/api/v3"


class DoubaoAdapter:
    name = "doubao"
    capabilities = frozenset({"text", "long_context", "cheap", "vision", "zh"})
    unit_cost_usd = 0.004  # 粗估，真实成本以返回为准

    def available(self) -> tuple[bool, str]:
        if not os.getenv("ARK_API_KEY"):
            return False, "缺环境变量 ARK_API_KEY"
        try:
            import openai  # noqa: F401
        except ImportError:
            return False, "缺 openai 库（pip install openai）"
        return True, "ok"

    def run(self, handoff: Handoff, timeout_s: int) -> RunResult:
        from openai import OpenAI

        model = os.getenv("DOUBAO_MODEL", "doubao-seed-evolving")
        client = OpenAI(
            base_url=os.getenv("ARK_BASE_URL", DEFAULT_BASE),
            api_key=os.environ["ARK_API_KEY"],
            timeout=min(timeout_s, 120),  # API 调用 120 秒没回就算废了，别让人干等
            max_retries=0,  # 不重试：重试会让"卡住"变成"卡很久"，而且用户看不见
        )
        t0 = time.perf_counter()

        # 思考型模型默认会先"想"几千个 token 再回答。
        # 对翻译、压缩这类任务，那几千 token 全是浪费——关掉它速度能快一个数量级。
        # 优先级：单条任务的 thinking 参数 > 环境变量 DOUBAO_THINKING > 默认关。
        extra: dict = {}
        if handoff.thinking is None:
            want_thinking = os.getenv("DOUBAO_THINKING", "off").lower() in ("on", "1", "true")
        else:
            want_thinking = bool(handoff.thinking)
        if not want_thinking:
            extra["extra_body"] = {"thinking": {"type": "disabled"}}

        resp = client.chat.completions.create(
            model=model,
            messages=[{
                "role": "user",
                "content": build_user_content(handoff.intent, handoff.images),
            }],
            **extra,
        )
        latency = int((time.perf_counter() - t0) * 1000)

        text = resp.choices[0].message.content or ""
        usage = getattr(resp, "usage", None)

        # 思考型模型会额外返回 reasoning_content（方舟扩展字段）。
        # 关掉思考时它不存在；打开时可以拿来看它到底在想什么。
        reasoning = ""
        try:
            msg = resp.choices[0].message
            reasoning = getattr(msg, "reasoning_content", "") or ""
            if not reasoning:
                extra = getattr(msg, "model_extra", None) or {}
                reasoning = str(extra.get("reasoning_content") or "")
        except Exception:
            reasoning = ""

        meta = {
            "model": model,
            "provider": "volcengine-ark",
            "thinking": "on" if want_thinking else "off",
        }
        if reasoning:
            # 截断：日志是给人看的，不是存档
            meta["reasoning"] = reasoning[:2000]

        return RunResult(
            ok=True,
            text=text,
            exit_code=0,
            usage_in=getattr(usage, "prompt_tokens", 0) or 0,
            usage_out=getattr(usage, "completion_tokens", 0) or 0,
            cost_usd=0.0,  # 方舟有免费额度，先记 0；真实计费接进来再填
            latency_ms=latency,
            meta=meta,
        )
