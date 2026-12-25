"""② 阶段契约 Buffer —— 数据核（数据集 / 经验回放）。

B 级二次开发：换成自研存储（如 C++ sum-tree 优先回放，M4 选修）。
同契约多实现：Python 版与 pybind11 的 C++ 版对调用方无差别。
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from ..types import Episode, Transition


class Buffer(ABC):
    @abstractmethod
    def add(self, transition: Transition) -> None:
        ...

    @abstractmethod
    def sample(self, n: int) -> list[Transition]:
        """采样 n 条（实现可带优先级/均衡等策略）。"""

    @abstractmethod
    def __len__(self) -> int:
        ...

    def extend(self, episode: Episode) -> None:
        """批量加入一个回合（默认逐条 add，实现可覆写以提效）。"""
        for t in episode.transitions:
            self.add(t)

    def all(self) -> list[Transition]:
        """返回全部样本（小数据集训练用；大数据集实现可不支持并抛错）。"""
        raise NotImplementedError
