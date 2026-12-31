"""MockFightEnv —— 不连游戏、不连机械臂的玩具对战环境。

目的：让整条内置流程在任何机器上端到端跑通（M0 冒烟）。
它模拟一场极简对战：双方血量，动作里「攻击位」越多越可能对敌方造成伤害，
距离随机变化；血量先归零者负。观测空间与真实游戏保持同构（dist/hp/gauge）。
"""

from __future__ import annotations

import random

from ..contracts.env import FightEnv
from ..spaces import Box, Dict, MultiBinary
from ..types import Action, ControlMode, Obs
from ..registry import register

# 10 个按键：Fire1-6 + 上下左右（与游戏 new_key_inputs 对齐）
N_KEYS = 10
# 前 6 位视为攻击键（与 Fire1-6 对应）
ATTACK_BITS = slice(0, 6)


@register("env", "mock")
class MockFightEnv(FightEnv):
    def __init__(self, max_steps: int = 60, seed: int | None = None):
        self.max_steps = int(max_steps)
        self.rng = random.Random(seed)
        self.observation_space = Dict(
            {
                "dist": Box(0.0, 10.0, 1),
                "hp_self": Box(0.0, 100.0, 1),
                "hp_enemy": Box(0.0, 100.0, 1),
                "gauge": Box(0.0, 100.0, 1),
            }
        )
        self.action_space = MultiBinary(N_KEYS)
        self._mode = ControlMode.AUTONOMY
        self._intervened = False
        self._reset_state()

    def _reset_state(self) -> None:
        self.hp_self = 100.0
        self.hp_enemy = 100.0
        self.gauge = 0.0
        self.dist = self.rng.uniform(0.0, 10.0)
        self.t = 0

    def _obs(self) -> Obs:
        return {
            "dist": [self.dist],
            "hp_self": [self.hp_self],
            "hp_enemy": [self.hp_enemy],
            "gauge": [self.gauge],
        }

    def reset(self) -> Obs:
        self._reset_state()
        return self._obs()

    def step(self, action: Action) -> tuple[Obs, float, bool, dict]:
        if not self.action_space.contains(action):
            raise ValueError(f"非法动作: {action}")
        self.t += 1
        attacks = sum(action[ATTACK_BITS])

        # 近距离时攻击更易命中；敌方也会还手
        hit = attacks > 0 and self.dist < 4.0 and self.rng.random() < 0.6
        dmg_to_enemy = (5.0 + 2.0 * attacks) if hit else 0.0
        dmg_to_self = 4.0 if self.rng.random() < 0.3 else 0.0

        self.hp_enemy = max(0.0, self.hp_enemy - dmg_to_enemy)
        self.hp_self = max(0.0, self.hp_self - dmg_to_self)
        self.gauge = min(100.0, self.gauge + attacks)
        self.dist = max(0.0, min(10.0, self.dist + self.rng.uniform(-1.5, 1.5)))

        done = self.hp_self <= 0 or self.hp_enemy <= 0 or self.t >= self.max_steps
        win = self.hp_enemy <= 0 < self.hp_self
        reward = dmg_to_enemy - dmg_to_self + (50.0 if win else 0.0)
        info = {
            "damage_dealt": dmg_to_enemy,
            "damage_taken": dmg_to_self,
            "win": bool(win),
            "ko": bool(self.hp_enemy <= 0 or self.hp_self <= 0),
            "intervened": self._intervened,
        }
        if self._intervened:
            info["executed_action"] = list(action)   # 本环境的接管由调用方传入 read_teleop() 的动作实现
        return self._obs(), reward, done, info

    def set_control_mode(self, mode: ControlMode) -> None:
        self._mode = ControlMode(mode)

    def read_teleop(self) -> Action:
        """模拟一段「称职」的遥操作示范：近身全力攻击，远则靠近。

        这代表孩子/主臂的合理打法，是行为克隆的学习目标。保留极小噪声以贴近真人。
        """
        self._intervened = self._mode == ControlMode.INTERVENTION
        a = [0] * N_KEYS
        if self.dist < 4.0:
            for i in range(6):          # 近身：六个攻击键全开（本环境伤害随攻击数增）
                a[i] = 1
            if self.rng.random() < 0.05:  # 极小噪声
                a[self.rng.randrange(0, 6)] = 0
        else:
            a[9] = 1                    # 远距离：靠近（索引 9 = 右，示意）
        return a

    def last_intervention(self) -> bool:
        return self._intervened
