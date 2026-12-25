"""B2：PyTorch 行为克隆（小 MLP），可上 GPU、通向 VLA。

- `BCTorchTrainer`(trainer="bc_torch")：MLP + BCEWithLogits，支持 device=auto/cpu/cuda。
- `TorchMLPPolicy`(policy="bc_torch")：加载 .pt，推理 sigmoid>0.5 则按下。

与 bc_linear 同接口（Trainer/Policy）、同编码契约（ml/encoding.py）。
**torch 延迟导入**：不装 torch 也能 import 本模块与注册；仅 fit()/load() 时需要 torch。
真·GPU 训练在用户的 Windows N 卡上：device="cuda"（或 "auto"）。
"""

from __future__ import annotations

import os
import time

from ..contracts.buffer import Buffer
from ..contracts.policy import Policy
from ..contracts.trainer import Trainer
from ..types import Action, Checkpoint, Obs
from ..registry import register
from .encoding import (
    ENCODING_VERSION,
    action_to_bits,
    fit_normalizer,
    flatten_obs,
    normalize,
    obs_order,
)


def _resolve_device(device: str):
    import torch
    if device in (None, "", "auto"):
        return "cuda" if torch.cuda.is_available() else "cpu"
    return device


def _build_mlp(n_in: int, hidden: int, n_out: int):
    import torch.nn as nn
    return nn.Sequential(
        nn.Linear(n_in, hidden),
        nn.ReLU(),
        nn.Linear(hidden, n_out),
    )


@register("trainer", "bc_torch")
class BCTorchTrainer(Trainer):
    def fit(self, dataset: Buffer, cfg: dict) -> Checkpoint:
        import torch
        import torch.nn as nn

        epochs = int(cfg.get("epochs", 100))
        lr = float(cfg.get("lr", 1e-2))
        hidden = int(cfg.get("hidden", 32))
        batch = int(cfg.get("batch_size", 64))
        device = _resolve_device(cfg.get("device", "auto"))
        out_dir = cfg.get("out_dir", "runs")
        seed = int(cfg.get("seed", 0))
        os.makedirs(out_dir, exist_ok=True)
        torch.manual_seed(seed)

        data = dataset.all()
        if not data:
            raise ValueError("空数据集，无法训练")

        order = obs_order(data[0].obs)
        Xraw = [flatten_obs(t.obs, order) for t in data]
        Y = [action_to_bits(t.action) for t in data]
        feat_min, feat_scale = fit_normalizer(Xraw)
        X = [normalize(x, feat_min, feat_scale) for x in Xraw]
        n_feat, n_act = len(X[0]), len(Y[0])

        xt = torch.tensor(X, dtype=torch.float32, device=device)
        yt = torch.tensor(Y, dtype=torch.float32, device=device)
        n = xt.shape[0]

        model = _build_mlp(n_feat, hidden, n_act).to(device)
        opt = torch.optim.Adam(model.parameters(), lr=lr)
        loss_fn = nn.BCEWithLogitsLoss()

        history = []
        for ep in range(epochs):
            perm = torch.randperm(n, device=device)
            model.train()
            for s in range(0, n, batch):
                bi = perm[s:s + batch]
                opt.zero_grad()
                logits = model(xt[bi])
                loss = loss_fn(logits, yt[bi])
                loss.backward()
                opt.step()
            model.eval()
            with torch.no_grad():
                logits = model(xt)
                full_loss = loss_fn(logits, yt).item()
                acc = (((logits > 0).float()) == yt).float().mean().item()
            history.append({"epoch": ep, "loss": round(full_loss, 4), "acc": round(acc, 4)})

        path = os.path.join(out_dir, f"bc_torch_{int(time.time())}.pt")
        torch.save({
            "kind": "bc_torch",
            "encoding_version": ENCODING_VERSION,
            "order": order,
            "feat_min": feat_min,
            "feat_scale": feat_scale,
            "n_actions": n_act,
            "hidden": hidden,
            "state_dict": model.state_dict(),
            "history": history,
        }, path)
        meta = {
            "trainer": "bc_torch",
            "num_samples": n,
            "epochs": epochs,
            "device": device,
            "final_loss": history[-1]["loss"],
            "final_acc": history[-1]["acc"],
        }
        return Checkpoint(path=path, meta=meta)


@register("policy", "bc_torch")
class TorchMLPPolicy(Policy):
    def __init__(self, action_space=None, device: str = "auto"):
        self.action_space = action_space
        self._device_pref = device
        self._loaded = False

    def load(self, path: str) -> None:
        import torch
        device = _resolve_device(self._device_pref)
        blob = torch.load(path, map_location=device)
        if blob.get("encoding_version") != ENCODING_VERSION:
            raise ValueError(
                f"编码版本不符：{blob.get('encoding_version')} != {ENCODING_VERSION}"
            )
        self.order = [tuple(o) for o in blob["order"]]
        self.feat_min = blob["feat_min"]
        self.feat_scale = blob["feat_scale"]
        self.n_act = blob["n_actions"]
        self.device = device
        self.model = _build_mlp(len(self.feat_min), blob["hidden"], self.n_act).to(device)
        self.model.load_state_dict(blob["state_dict"])
        self.model.eval()
        self._loaded = True

    def act(self, obs: Obs) -> Action:
        import torch
        if not self._loaded:
            raise RuntimeError("TorchMLPPolicy 未加载权重，请先 load(checkpoint)")
        x = normalize(flatten_obs(obs, self.order), self.feat_min, self.feat_scale)
        with torch.no_grad():
            logits = self.model(torch.tensor([x], dtype=torch.float32, device=self.device))
            bits = (logits[0] > 0).int().tolist()
        return bits
