"""② 阶段契约 Trainer —— 预训练 / 后训练核。

同一接口承载：预训练（行为克隆）与后训练（DAgger / 偏好 / 强化）。
B 级二次开发：换成自研训练算法。
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from .buffer import Buffer
from ..types import Checkpoint


class Trainer(ABC):
    @abstractmethod
    def fit(self, dataset: Buffer, cfg: dict) -> Checkpoint:
        """在数据集上训练，返回可被 Policy.load 消费的 Checkpoint。

        cfg 约定（示例）：{"epochs": int, "lr": float, "out_dir": str, ...}
        """
