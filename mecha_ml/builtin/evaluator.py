"""参考实现：胜率评估器（评估核）。"""

from __future__ import annotations

from ..contracts.env import FightEnv
from ..contracts.evaluator import Evaluator
from ..contracts.policy import Policy
from ..types import Metrics
from ..registry import register


@register("evaluator", "winrate")
class WinRateEvaluator(Evaluator):
    def evaluate(self, policy: Policy, env: FightEnv, n: int) -> Metrics:
        wins = 0
        total_damage = 0.0
        total_taken = 0.0
        kos = 0
        for _ in range(n):
            obs = env.reset()
            policy.reset()
            done = False
            while not done:
                action = policy.act(obs)
                obs, _reward, done, info = env.step(action)
                total_damage += float(info.get("damage_dealt", 0.0))
                total_taken += float(info.get("damage_taken", 0.0))
            if info.get("win"):
                wins += 1
            if info.get("ko"):
                kos += 1
        n = max(1, n)
        return {
            "episodes": float(n),
            "win_rate": wins / n,
            "ko_rate": kos / n,
            "avg_damage_dealt": total_damage / n,
            "avg_damage_taken": total_taken / n,
        }
