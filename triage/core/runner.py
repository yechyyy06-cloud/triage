"""调度器：按候选链依次尝试，边花钱边记账，全过程落盘。

这是唯一一个「串起所有东西」的文件。
读它的顺序：dispatch() -> 跳过不可用的 -> 检查预算 -> 跑 -> 记录 -> 成功就返回
"""

from __future__ import annotations

import time
import traceback
from typing import Any, Callable

from . import router
from .adapter import AdapterUnavailable, Registry
from .recorder import Recorder
from .types import Handoff, Task, new_id, now_iso


class BudgetExceeded(RuntimeError):
    """预算烧完了。宁可停，不要让 agent 继续跑。"""


def dispatch(
    task: Task,
    registry: Registry,
    recorder: Recorder,
    force: str | None = None,
    policy: str = "auto",
    on_attempt: "Callable[[str, str], None] | None" = None,
) -> dict[str, Any]:
    """把一件活派出去。返回这次的 record（同时已写进 index.jsonl）。

    force      : 强制指定后端，跳过路由（调试和做对比实验时用）
    policy     : 写进记录里的策略名。将来做 A/B 对比就靠它分组。
    on_attempt : 每次尝试前的回调 (后端名, 说明)。用来告诉用户"正在试谁"，
                 否则后端卡住时用户面对的是黑屏，分不清死了还是在干活。
    """

    def notify(name: str, msg: str) -> None:
        if on_attempt:
            on_attempt(name, msg)

    chain = [force] if force else router.chain_for(task)
    kind = "forced" if force else router.classify(task)

    attempts: list[dict[str, Any]] = []
    spent = 0.0
    started = now_iso()

    for name in chain:
        # 1) 后端存在吗
        try:
            adapter = registry.get(name)
        except KeyError as e:
            attempts.append({"agent": name, "skipped": str(e)})
            continue

        # 2) 现在能用吗（没 key / 没装 CLI 就跳过，这是正常情况）
        ok, why = adapter.available()
        if not ok:
            notify(name, f"skip {why}")
            attempts.append({"agent": name, "skipped": why})
            continue

        # 3) 钱够吗
        if spent + adapter.unit_cost_usd > task.budget_usd:
            notify(name, "skip 预算不足")
            attempts.append({"agent": name, "skipped": "预算不足，跳过"})
            continue

        # 4) 派活
        handoff = Handoff(
            task_id=task.task_id,
            to_agent=name,
            intent=task.prompt,
            images=list(task.images),
            thinking=task.thinking,
            budget_usd=task.budget_usd - spent,
        )
        run_id = new_id("r")
        run_dir = recorder.begin(run_id)
        recorder.write_json(run_dir, "record.json", handoff.as_dict())

        t0 = time.perf_counter()
        notify(name, "start")
        try:
            result = adapter.run(handoff, task.timeout_s)
            err = None
        except AdapterUnavailable as e:
            attempts.append({"agent": name, "skipped": str(e)})
            continue
        except Exception as e:  # 后端崩了，记下来，降级
            err = f"{type(e).__name__}: {e}"
            recorder.write_trace(run_dir, "raw.stderr", traceback.format_exc())
            attempts.append({"agent": name, "error": err})
            continue

        latency_ms = int((time.perf_counter() - t0) * 1000)
        spent += result.cost_usd

        record = {
            "run_id": run_id,
            "task_id": task.task_id,
            "agent": name,
            "kind": kind,
            "policy": policy,
            "ok": result.ok,
            "exit_code": result.exit_code,
            "prompt": task.prompt,
            "text": result.text,
            "usage": {"in": result.usage_in, "out": result.usage_out},
            "cost_usd": round(result.cost_usd, 6),
            "latency_ms": latency_ms,
            "started_at": started,
            "finished_at": now_iso(),
            "attempts": attempts,
            "trace_dir": str(run_dir),
            "meta": result.meta,
        }
        recorder.append(record)

        if result.ok:
            return record

        attempts.append({"agent": name, "error": f"exit_code={result.exit_code}"})

    # 全都失败
    fail = {
        "run_id": new_id("r"),
        "task_id": task.task_id,
        "agent": None,
        "kind": kind,
        "policy": policy,
        "ok": False,
        "prompt": task.prompt,
        "text": "",
        "usage": {"in": 0, "out": 0},
        "cost_usd": round(spent, 6),
        "latency_ms": 0,
        "started_at": started,
        "finished_at": now_iso(),
        "attempts": attempts,
        "trace_dir": "",
        "meta": {"error": "所有候选后端都不可用或都失败了"},
    }
    recorder.append(fail)
    return fail
