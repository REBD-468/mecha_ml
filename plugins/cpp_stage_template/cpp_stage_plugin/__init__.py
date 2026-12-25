"""把 C++ 扩展里的 CppRulePolicy 注册进 mecha_ml（kind=pybind11）。

import 本包即注册；之后配置里 policy.name 填 "cpp_rule_policy" 即可，
内置流程无差别调用——这就是「同契约、两实现、两语言」。
"""

from __future__ import annotations

from mecha_ml.registry import Kind, register
from mecha_ml.spaces import Space

from ._core import CppRulePolicy  # 由 src/my_policy.cpp 编译而来


@register("policy", "cpp_rule_policy", kind=Kind.PYBIND11)
def _make(action_space: Space, attack_dist: float = 4.0):
    # 工厂：把 Python 侧的 action_space 维度传给 C++ 实现
    return CppRulePolicy(action_dim=action_space.n, attack_dist=attack_dist)
