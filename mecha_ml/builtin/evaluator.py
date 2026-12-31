"""参考实现：胜率评估器（评估核）。"""

from __future__ import annotations

from ..contracts.env import FightEnv
from ..contracts.evaluator import Evaluator
from ..contracts.policy import Policy
from ..types import Metrics
from ..registry import register


@register("evaluator", "winrate")
class WinRateEvaluator(Evaluator):
    """max_steps：单回合步数上限。超过仍未结束的回合按没赢计，并计入 timeout_rate。

    防止游戏一直不报告 done 时评估卡死；timeout_rate > 0 通常说明环境的回合结束判断有问题。
    """

    def __init__(self, max_steps: int = 10000):
        if max_steps < 1:
            raise ValueError(f"max_steps 必须 >= 1，收到 {max_steps}")
        self.max_steps = int(max_steps)

    def evaluate(self, policy: Policy, env: FightEnv, n: int) -> Metrics:
        wins = 0
        total_damage = 0.0
        total_taken = 0.0
        kos = 0
        timeouts = 0
        for _ in range(n):
            obs = env.reset()
            policy.reset()
            for _step in range(self.max_steps):
                action = policy.act(obs)
                obs, _reward, done, info = env.step(action)
                total_damage += float(info.get("damage_dealt", 0.0))
                total_taken += float(info.get("damage_taken", 0.0))
                if done:
                    break
            else:
                timeouts += 1
                continue
            if info.get("win"):
                wins += 1
            if info.get("ko"):
                kos += 1
        n = max(1, n)
        return {
            "episodes": float(n),
            "win_rate": wins / n,
            "ko_rate": kos / n,
            "timeout_rate": timeouts / n,
            "avg_damage_dealt": total_damage / n,
            "avg_damage_taken": total_taken / n,
        }
