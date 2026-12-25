"""参考桩：内存缓冲（数据核的最小实现，纯 Python list）。

M4 选修轨道会提供同接口的 C++ 优先回放（sum-tree），可一行配置替换本实现。
"""

from __future__ import annotations

import random

from ..contracts.buffer import Buffer
from ..types import Transition
from ..registry import register


@register("buffer", "memory")
class MemoryBuffer(Buffer):
    def __init__(self, capacity: int | None = None):
        self.capacity = capacity
        self._data: list[Transition] = []

    def add(self, transition: Transition) -> None:
        self._data.append(transition)
        if self.capacity is not None and len(self._data) > self.capacity:
            self._data.pop(0)

    def sample(self, n: int) -> list[Transition]:
        if not self._data:
            return []
        k = min(n, len(self._data))
        return random.sample(self._data, k)

    def __len__(self) -> int:
        return len(self._data)

    def all(self) -> list[Transition]:
        return list(self._data)
