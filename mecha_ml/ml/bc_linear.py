"""B1：依赖轻量的真·行为克隆（纯 Python，无 numpy/torch）。

- `BCLinearTrainer`（trainer="bc_linear"）：对 10 个按键各做一个逻辑回归，
  用 BCE + SGD 从示范数据里学"观测→该按键是否按下"。产出真权重 checkpoint。
- `LinearBCPolicy`（policy="bc_linear"）：加载权重，推理时 sigmoid>0.5 则按下。

规模小、CPU 可跑、随处可跑（契合 Mac Pro 当小模型训练工）。
真·神经网络/VLA 版(B2)按同接口（Trainer/Policy）替换，走 GPU。
"""

from __future__ import annotations

import json
import math
import os
import random
import time

from ..contracts.buffer import Buffer
from ..contracts.policy import Policy
from ..contracts.trainer import Trainer
from ..types import Action, Checkpoint, Obs
from ..registry import register
from .encoding import (
    ENCODING_VERSION,
    bits_to_action,
    fit_normalizer,
    flatten_obs,
    normalize,
    obs_order,
)


def _sigmoid(z: float) -> float:
    z = max(-30.0, min(30.0, z))
    return 1.0 / (1.0 + math.exp(-z))


@register("trainer", "bc_linear")
class BCLinearTrainer(Trainer):
    def fit(self, dataset: Buffer, cfg: dict) -> Checkpoint:
        epochs = int(cfg.get("epochs", 50))
        lr = float(cfg.get("lr", 0.1))
        out_dir = cfg.get("out_dir", "runs")
        seed = int(cfg.get("seed", 0))
        os.makedirs(out_dir, exist_ok=True)
        rng = random.Random(seed)

        data = dataset.all()
        if not data:
            raise ValueError("空数据集，无法训练")

        order = obs_order(data[0].obs)
        X = [flatten_obs(t.obs, order) for t in data]
        Y = [bits_to_action(t.action) for t in data]
        n_feat = len(X[0])
        n_act = len(Y[0])

        # 特征归一化（按训练集 min/scale），存进 checkpoint 供推理复用
        feat_min, feat_scale = fit_normalizer(X)
        Xn = [normalize(x, feat_min, feat_scale) for x in X]

        # 参数：每个按键一组权重
        W = [[0.0] * n_feat for _ in range(n_act)]
        b = [0.0] * n_act

        idx = list(range(len(Xn)))
        history = []
        for ep in range(epochs):
            rng.shuffle(idx)
            for i in idx:
                xi, yi = Xn[i], Y[i]
                for k in range(n_act):
                    z = b[k] + sum(W[k][j] * xi[j] for j in range(n_feat))
                    err = _sigmoid(z) - yi[k]
                    b[k] -= lr * err
                    wk = W[k]
                    for j in range(n_feat):
                        wk[j] -= lr * err * xi[j]
            loss, acc = _eval(W, b, Xn, Y)
            history.append({"epoch": ep, "loss": round(loss, 4), "acc": round(acc, 4)})

        path = os.path.join(out_dir, f"bc_linear_{int(time.time())}.json")
        payload = {
            "encoding_version": ENCODING_VERSION,
            "order": order,
            "feat_min": feat_min,
            "feat_scale": feat_scale,
            "n_actions": n_act,
            "W": W,
            "b": b,
            "history": history,
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False)
        meta = {
            "trainer": "bc_linear",
            "num_samples": len(data),
            "epochs": epochs,
            "final_loss": history[-1]["loss"],
            "final_acc": history[-1]["acc"],
        }
        return Checkpoint(path=path, meta=meta)


def _eval(W, b, Xn, Y):
    n_act = len(Y[0])
    n_feat = len(Xn[0])
    total = 0
    correct = 0
    loss = 0.0
    for xi, yi in zip(Xn, Y):
        for k in range(n_act):
            z = b[k] + sum(W[k][j] * xi[j] for j in range(n_feat))
            p = _sigmoid(z)
            loss += -(yi[k] * math.log(p + 1e-9) + (1 - yi[k]) * math.log(1 - p + 1e-9))
            correct += int((p > 0.5) == bool(yi[k]))
            total += 1
    return loss / total, correct / total


@register("policy", "bc_linear")
class LinearBCPolicy(Policy):
    def __init__(self, action_space=None):
        self.action_space = action_space
        self._loaded = False

    def load(self, path: str) -> None:
        with open(path, "r", encoding="utf-8") as f:
            p = json.load(f)
        if p.get("encoding_version") != ENCODING_VERSION:
            raise ValueError(
                f"编码版本不符：{p.get('encoding_version')} != {ENCODING_VERSION}"
            )
        self.order = [tuple(o) for o in p["order"]]
        self.feat_min = p["feat_min"]
        self.feat_scale = p["feat_scale"]
        self.W = p["W"]
        self.b = p["b"]
        self.n_act = p["n_actions"]
        self._loaded = True

    def act(self, obs: Obs) -> Action:
        if not self._loaded:
            raise RuntimeError("LinearBCPolicy 未加载权重，请先 load(checkpoint)")
        xn = normalize(flatten_obs(obs, self.order), self.feat_min, self.feat_scale)
        out = []
        for k in range(self.n_act):
            z = self.b[k] + sum(self.W[k][j] * xn[j] for j in range(len(xn)))
            out.append(1 if _sigmoid(z) > 0.5 else 0)
        return out
