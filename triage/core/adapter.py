"""适配器协议 + 注册表。

这个文件是整个项目的「插座标准」。
只要一个后端能实现 run() 和 available()，它就能插上来，
不管是 HTTP API、命令行程序、还是本地模型。
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from .types import Handoff, RunResult


class AdapterUnavailable(RuntimeError):
    """这个后端现在用不了：没装 CLI、没配 key、或者不在 PATH 上。

    注意：这是「预期内的失败」，不是 bug。调度器要能优雅地跳过它。
    """


@runtime_checkable
class AgentAdapter(Protocol):
    """一个后端必须提供的三样东西。"""

    name: str                    # 唯一名字，同时用作命令行里的 --to 参数
    capabilities: frozenset[str] # 能力标签，router 用它做过滤
    unit_cost_usd: float         # 一次调用的粗略成本，用来排序和熔断

    def available(self) -> tuple[bool, str]:
        """现在能不能用？（能不能用，原因一句话）"""
        ...

    def run(self, handoff: Handoff, timeout_s: int) -> RunResult:
        """干一件活。要么返回 RunResult，要么抛 AdapterUnavailable。"""
        ...


class Registry:
    """按名字管理所有适配器。故意做得很小，不做插件自动发现。"""

    def __init__(self) -> None:
        self._items: dict[str, AgentAdapter] = {}

    def register(self, adapter: AgentAdapter) -> None:
        if adapter.name in self._items:
            raise ValueError(f"adapter 重名了: {adapter.name}")
        self._items[adapter.name] = adapter

    def get(self, name: str) -> AgentAdapter:
        if name not in self._items:
            known = ", ".join(self._items) or "(空)"
            raise KeyError(f"没有这个 adapter: {name}；已有: {known}")
        return self._items[name]

    def names(self) -> list[str]:
        return list(self._items)

    def all(self) -> list[AgentAdapter]:
        return list(self._items.values())
