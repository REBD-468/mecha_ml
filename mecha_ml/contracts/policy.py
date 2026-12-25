"""② 阶段契约 Policy —— 推理核。

B 级二次开发：换成自研网络（LLM 式离散策略 / 具身 VLA）。
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from ..types import Action, Obs


class Policy(ABC):
    @abstractmethod
    def act(self, obs: Obs) -> Action:
        """给定观测，产出动作。"""

    def reset(self) -> None:
        """回合开始时清理内部状态（有状态策略如 RNN/序列模型覆写）。"""

    def save(self, path: str) -> None:
        """保存权重/参数。默认无操作（无参策略）。"""

    def load(self, path: str) -> None:
        """加载权重/参数。默认无操作。"""
