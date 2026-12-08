"""并发广播：把同一个问题同时发给多个后端。

和 dispatch() 的区别：
  dispatch()  选一个（失败才降级）——目标是"把这件事做完"
  run_many()  全部发出去        ——目标是"看不同模型怎么答"

两者共用同一套适配器和记录器，所以每次广播产生的 N 条记录
和手动跑 N 次完全一样，可以直接进 runs/index.jsonl 做对比分析。
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import replace
from typing import Any, Callable

from .adapter import Registry
from .recorder import Recorder
from .types import Task, new_id

MAX_WORKERS = 4


def run_many(
    task: Task,
    registry: Registry,
    recorder: Recorder,
    targets: list[str] | None = None,
    policy: str = "fanout",
    on_result: Callable[[dict], None] | None = None,
    on_start: Callable[[list[str]], None] | None = None,
) -> list[dict]:
    """把 task 同时发给多个后端，按完成顺序返回记录。

    targets 为空时，自动选所有"当前可用"的后端（mock 是假后端，不参与广播）。
    on_start 会在真正开始前收到目标名单，界面可以用它知道"总共该有几个回答"。
    """
    if targets:
        names = targets
    else:
        names = [a.name for a in registry.all()
                 if a.name != "mock" and a.available()[0]]
    # 去重但保持顺序
    seen: set[str] = set()
    names = [n for n in names if not (n in seen or seen.add(n))]

    if on_start:
        on_start(names)

    def one(name: str) -> dict:
        # 每个后端一个独立 task_id，否则日志里分不清哪条是哪家的
        sub = replace(task, task_id=new_id("t"))
        try:
            adapter = registry.get(name)
        except KeyError:
            return {
                "ok": False, "agent": name, "text": "",
                "latency_ms": 0, "usage": {"in": 0, "out": 0},
                "cost_usd": 0.0, "kind": "fanout", "policy": policy,
                "attempts": [{"agent": name, "error": "没有这个 adapter"}],
            }
        ok, why = adapter.available()
        if not ok:
            return {
                "ok": False, "agent": name, "text": "",
                "latency_ms": 0, "usage": {"in": 0, "out": 0},
                "cost_usd": 0.0, "kind": "fanout", "policy": policy,
                "attempts": [{"agent": name, "skipped": why}],
            }

        # 强制打到指定后端，不走路由
        from .runner import dispatch

        rec = dispatch(sub, registry, recorder, force=name, policy=policy)
        # dispatch 在"全部失败"时返回的 record 没有 agent 字段。
        # 广播里必须补上，否则界面只显示一个 "?"，用户不知道是哪家挂了。
        if not rec.get("agent"):
            rec["agent"] = name
        return rec

    results: list[dict] = []
    with ThreadPoolExecutor(max_workers=min(MAX_WORKERS, max(1, len(names)))) as pool:
        # 用 as_completed 而不是 map：map 按提交顺序返回，最快的那个
        # 也要等前面的完成。广播的体验是"谁先答谁先出"，必须按完成顺序。
        futures = [pool.submit(one, n) for n in names]
        for fut in as_completed(futures):
            try:
                rec = fut.result()
            except Exception as e:  # 单个后端炸了不能带塌整批
                rec = {
                    "ok": False, "agent": None, "text": "",
                    "latency_ms": 0, "usage": {"in": 0, "out": 0},
                    "cost_usd": 0.0, "kind": "fanout", "policy": policy,
                    "attempts": [{"agent": "?", "error": f"{type(e).__name__}: {e}"}],
                }
            results.append(rec)
            if on_result:
                on_result(rec)
    return results
