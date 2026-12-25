"""参考桩：随机策略（推理核的最小实现）。"""

from __future__ import annotations

from ..contracts.policy import Policy
from ..spaces import Space
from ..types import Action, Obs
from ..registry import register


@register("policy", "random")
class RandomPolicy(Policy):
    def __init__(self, action_space: Space):
        self.action_space = action_space

    def act(self, obs: Obs) -> Action:
        return self.action_space.sample()
