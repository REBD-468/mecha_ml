"""参考实现：两个常用奖励（奖励核）。

教学留白：后训练阶段鼓励孩子自定义奖励，替换这里。
"""

from __future__ import annotations

from ..contracts.reward import RewardFn
from ..types import Action, Obs
from ..registry import register


@register("reward", "win")
class WinReward(RewardFn):
    """只看胜负：赢 +1，输 -1，其余 0。"""

    def __call__(self, obs: Obs, action: Action, next_obs: Obs, info: dict) -> float:
        if info.get("win"):
            return 1.0
        if info.get("ko") and not info.get("win"):
            return -1.0
        return 0.0


@register("reward", "damage")
class DamageReward(RewardFn):
    """造成伤害为正、受到伤害为负。"""

    def __call__(self, obs: Obs, action: Action, next_obs: Obs, info: dict) -> float:
        return float(info.get("damage_dealt", 0.0)) - float(info.get("damage_taken", 0.0))
