"""所有数据结构的唯一定义处。

为什么要单独一个文件？因为「数据长什么样」是全项目最不该反复改的东西。
换了后端、换了 router，这些结构都不该动。
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


def new_id(prefix: str) -> str:
    """生成一个可读、可排序、几乎不会撞的编号，比如 r-20261202-a1b2c3d4。"""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    return f"{prefix}-{stamp}-{uuid.uuid4().hex[:8]}"


def now_iso() -> str:
    """本地时区的 ISO 时间戳，带偏移量。比裸 UTC 好读。"""
    return datetime.now().astimezone().isoformat(timespec="seconds")


@dataclass
class Task:
    """你交给系统的一件事。注意：这里只有「描述」，没有「谁来干」。"""

    prompt: str
    task_id: str = ""
    kind: str = "general"          # 显式指定任务类型；留 general 就让 router 猜
    workdir: str = "."
    files: list[str] = field(default_factory=list)
    images: list[str] = field(default_factory=list)  # data:image/...;base64,... 
    tags: list[str] = field(default_factory=list)
    thinking: bool | None = None   # None=跟随后端默认；True/False=这一条强制开关
    budget_usd: float = 0.50       # 这一件事最多花多少钱，超了就停
    timeout_s: int = 300

    def __post_init__(self) -> None:
        if not self.task_id:
            self.task_id = new_id("t")


@dataclass
class Handoff:
    """派活单。这是多 agent 系统里最容易做错的东西。

    错误做法：把一段自然语言丢给下一个 agent（"帮我把上面那个改改"）。
    正确做法：意图 + 产物路径 + 约束 + 可判定的完成条件，全是结构化的。
    """

    task_id: str
    to_agent: str
    intent: str                                  # 一句话：要它干什么
    from_agent: str = "orchestrator"
    artifacts: list[str] = field(default_factory=list)   # 文件路径，不是文件内容
    images: list[str] = field(default_factory=list)      # data URL，跟着活一起走
    thinking: bool | None = None                         # 这一条是否开启深度思考
    constraints: list[str] = field(default_factory=list) # "别改 tests/"、"只用标准库"
    done_when: list[str] = field(default_factory=list)   # 可判定的完成条件
    budget_usd: float = 0.50

    def as_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "from_agent": self.from_agent,
            "to_agent": self.to_agent,
            "intent": self.intent,
            "artifacts": self.artifacts,
            "image_count": len(self.images),  # 别把 base64 写进日志，太大了
            "constraints": self.constraints,
            "done_when": self.done_when,
            "budget_usd": self.budget_usd,
        }


@dataclass
class RunResult:
    """一个后端跑完之后必须交回来的东西。四个 adapter 全都长这样。"""

    ok: bool
    text: str = ""
    exit_code: int = 0
    usage_in: int = 0
    usage_out: int = 0
    cost_usd: float = 0.0
    latency_ms: int = 0
    meta: dict[str, Any] = field(default_factory=dict)
