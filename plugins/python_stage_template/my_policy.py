"""Python 阶段插件模板 —— 自研一个 Policy（B 级二次开发）。

用法：
    1. 复制本文件，实现你的算法（这里演示一个「近距离就出拳」的规则策略）。
    2. 保证它被 import（例如在你的包 __init__ 里），注册即生效。
    3. 在配置的 policy.name 填 "my_rule_policy"。

把本模板里的 import 从相对改为 `mecha_ml.*` 绝对导入即可在你自己的包里用。
"""

from __future__ import annotations

from mecha_ml.contracts.policy import Policy
from mecha_ml.spaces import Space
from mecha_ml.types import Action, Obs
from mecha_ml.registry import register


@register("policy", "my_rule_policy")  # kind 默认 python
class MyRulePolicy(Policy):
    def __init__(self, action_space: Space, attack_dist: float = 4.0):
        self.action_space = action_space
        self.attack_dist = attack_dist

    def act(self, obs: Obs) -> Action:
        dist = obs["dist"][0]
        a = [0] * self.action_space.n  # action_space 是 MultiBinary(10)
        if dist < self.attack_dist:
            a[0] = 1  # Fire1 出拳
        else:
            a[9] = 1  # 右（靠近）
        return a
