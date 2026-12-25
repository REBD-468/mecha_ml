"""三层契约（M0 冻结）。

① 环境层  —— FightEnv（A 级二次开发的地基；游戏当 gym 式环境）
② 阶段层  —— Policy / Trainer / Buffer / RewardFn / Collector / Evaluator（B 级：换单阶段算法）
③ 流程层  —— Pipeline（内置主线，也可整体替换）
"""

from .env import FightEnv
from .policy import Policy
from .trainer import Trainer
from .buffer import Buffer
from .reward import RewardFn
from .collector import Collector, Actor
from .evaluator import Evaluator
from .pipeline import Pipeline
from .manage import DatasetStore, ArtifactStore, RunStore

__all__ = [
    "FightEnv",
    "Policy",
    "Trainer",
    "Buffer",
    "RewardFn",
    "Collector",
    "Actor",
    "Evaluator",
    "Pipeline",
    "DatasetStore",
    "ArtifactStore",
    "RunStore",
]
