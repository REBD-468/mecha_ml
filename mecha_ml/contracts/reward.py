"""② 阶段契约 RewardFn —— 奖励核（后训练）。

B 级二次开发 / 教学留白：孩子在后训练阶段自己定义奖励（赢+1？多造成伤害？少挨打？）。
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from ..types import Action, Obs


class RewardFn(ABC):
    @abstractmethod
    def __call__(self, obs: Obs, action: Action, next_obs: Obs, info: dict) -> float:
        """基于一步转移计算奖励（环境自带真值如胜负/伤害可直接用 info）。"""
