"""参考桩：行为克隆训练器（预训练核的占位实现）。

M0 不引入 PyTorch：它只「统计数据、写出一个 checkpoint 文件」以打通流程。
M2 用真实 BC（PyTorch/LeRobot）按同接口替换——调用方与编排不变。
"""

from __future__ import annotations

import json
import os
import time

from ..contracts.buffer import Buffer
from ..contracts.trainer import Trainer
from ..types import Checkpoint
from ..registry import register


@register("trainer", "bc_stub")
class BCStubTrainer(Trainer):
    def fit(self, dataset: Buffer, cfg: dict) -> Checkpoint:
        epochs = int(cfg.get("epochs", 1))
        out_dir = cfg.get("out_dir", "runs")
        os.makedirs(out_dir, exist_ok=True)
        n = len(dataset)

        # 占位「训练」：仅记录过程，证明流程贯通
        history = []
        for e in range(epochs):
            # 假 loss，仅示意曲线会在仪表盘里下降
            history.append({"epoch": e, "loss": round(1.0 / (e + 1), 4)})

        path = os.path.join(out_dir, f"bc_stub_{int(time.time())}.json")
        meta = {
            "trainer": "bc_stub",
            "num_samples": n,
            "epochs": epochs,
            "history": history,
            "note": "M0 占位实现，无真实权重；M2 由 PyTorch/LeRobot BC 替换",
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)
        return Checkpoint(path=path, meta=meta)
