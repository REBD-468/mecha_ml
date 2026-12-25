"""② 阶段契约 Evaluator —— 评估核。

对内置规则 AI 跑 N 场，算胜率/伤害/KO 等指标（与基线并排）。
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from .env import FightEnv
from .policy import Policy
from ..types import Metrics


class Evaluator(ABC):
    @abstractmethod
    def evaluate(self, policy: Policy, env: FightEnv, n: int) -> Metrics:
        """评估策略，返回指标字典（如 {"win_rate": .., "avg_damage": ..}）。"""
