"""路由器：决定「这件事派给谁」。

三层，从上到下，越往上越可靠：

  第 1 层  显式指定（用户在 tags 或 kind 里写死）—— 永远优先
  第 2 层  规则分类（看文件类型、要不要改代码、是不是中文批处理）
  第 3 层  能力过滤 + 成本排序 + 降级链

故意不用 LLM 做分类。理由：
  - 多一次模型调用就多一次不确定
  - 出错时你无法向别人解释「为什么派给了它」
  - 而「能解释」正是这个项目要证明的东西
"""

from __future__ import annotations

from .types import Task

# 每一类任务的候选后端顺序：前面的先试，失败/不可用就往下降级。
# 这张表就是项目的「世界知识」，改它就等于改策略。
ROUTES: dict[str, list[str]] = {
    "mock":              ["mock"],
    "sensitive":         ["ollama"],          # 只有一项：敏感任务不许降级到云端
    "repo_refactor":     ["claude-code", "codex", "doubao"],
    "single_file_patch": ["codex", "claude-code", "doubao"],
    "multimodal_long":   ["gemini", "doubao"],
    "bulk_zh":           ["doubao", "gemini"],
    "translate":         ["doubao", "gemini"],
    "general":           ["doubao", "gemini", "claude-code"],
}

DEFAULT_ROUTE = "general"


def classify(task: Task) -> str:
    """把一个 Task 归到 ROUTES 里的某一类。

    顺序很重要：越具体的判断越靠前。
    """
    tags = {t.lower() for t in task.tags}

    # 第 1 层：显式指定
    if "mock" in tags or task.kind == "mock":
        return "mock"
    if task.kind in ROUTES and task.kind != DEFAULT_ROUTE:
        return task.kind

    # 敏感任务必须排在最前面：它优先于一切基于文件/标签的推断。
    # 一个敏感的 PDF 仍然是敏感的，不能因为带 .pdf 就被送去 Gemini。
    if tags & {"sensitive", "private", "local"}:
        return "sensitive"

    # 第 2 层：规则
    suffixes = {f.rsplit(".", 1)[-1].lower() for f in task.files if "." in f}
    if suffixes & {"pdf", "mp4", "mov", "pptx"}:
        return "multimodal_long"

    needs_edit = bool({"edit", "code", "patch"} & tags)
    if needs_edit and len(task.files) > 5:
        return "repo_refactor"
    if needs_edit:
        return "single_file_patch"

    if "zh" in tags and "bulk" in tags:
        return "bulk_zh"
    if "bulk" in tags:
        return "bulk_zh"
    if "translate" in tags:
        return "translate"

    # 第 3 层：兜底
    return DEFAULT_ROUTE


def chain_for(task: Task) -> list[str]:
    """给出这件事要依次尝试的后端列表。"""
    return list(ROUTES[classify(task)])


def estimate(task: Task, unit_cost_usd: float) -> float:
    """粗略估算。故意做得很笨：一个固定基数。
    真实项目里可以按 prompt 长度 × 单价算，但先别急着精确。
    """
    return unit_cost_usd
