"""假后端：不需要任何 key、任何网络，就能把整条流水线跑完。

为什么第一个写它？因为你需要先证明「管道通了」，再往里接真东西。
否则一旦报错，你分不清是管道坏了还是 key 配错了。
"""

from __future__ import annotations

import time

from ..core.types import Handoff, RunResult


class MockAdapter:
    name = "mock"
    capabilities = frozenset({"text"})
    unit_cost_usd = 0.0

    def available(self) -> tuple[bool, str]:
        return True, "内置假后端，永远可用"

    def run(self, handoff: Handoff, timeout_s: int) -> RunResult:
        t0 = time.perf_counter()
        text = (
            "[mock] 我收到了一个任务。\n"
            f"  task_id : {handoff.task_id}\n"
            f"  intent  : {handoff.intent}\n"
            f"  budget  : ${handoff.budget_usd:.2f}\n"
            "这是假后端，用来验证管道。接上真后端后它会自动被换掉。"
        )
        return RunResult(
            ok=True,
            text=text,
            exit_code=0,
            usage_in=len(handoff.intent),
            usage_out=len(text),
            cost_usd=0.0,
            latency_ms=int((time.perf_counter() - t0) * 1000),
            meta={"mock": True},
        )
