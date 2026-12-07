"""所有后端适配器。每个文件一个后端，互不依赖。"""

from .mock import MockAdapter

__all__ = ["MockAdapter"]
