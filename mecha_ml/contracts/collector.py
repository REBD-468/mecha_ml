"""② 阶段契约 Collector —— 数据采集核。

Actor 是「观测→动作」的可调用：遥操作用 env.read_teleop 包一层，自主用 policy.act。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Callable

from .env import FightEnv
from ..types import Action, Episode, Obs

# 采集时的动作来源：给观测返回动作
Actor = Callable[[Obs], Action]


class Collector(ABC):
    @abstractmethod
    def collect(self, env: FightEnv, actor: Actor, cfg: dict) -> list[Episode]:
        """用 actor 在 env 上跑若干回合，产出带 source 标记的 Episode 列表。

        cfg 约定（示例）：{"episodes": int, "max_steps": int, "source": "teleop"}
        """
