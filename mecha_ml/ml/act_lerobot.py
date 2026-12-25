"""B2+：LeRobot ACT（Action Chunking Transformer）接入。

- `ACTLeRobotTrainer`(trainer="act_lerobot")：用 LeRobot 官方 ACTPolicy 训练，一次预测未来 K 步动作。
- `ACTLeRobotPolicy`(policy="act_lerobot")：加载 .pt，有状态推理（动作队列 / 时间集成），
  每回合必须 reset()（评估器已按契约调用）。

与 bc_torch 同接口、同编码契约（ml/encoding.py）、checkpoint 同为单个 .pt，故 Pipeline 与
Store 零改动。**torch / lerobot 延迟导入**：不装也能 import 本模块与注册。

归一化由我们的编码契约完成，LeRobot 侧一律 IDENTITY —— 各版本 LeRobot 的归一化位置不同
（旧版在 policy 内，新版在 processor），这样做可不受其影响。
当前只用状态观测；图像输入留待 FightEnv 提供画面后再加。
"""

from __future__ import annotations

import os
import time

from ..contracts.buffer import Buffer
from ..contracts.policy import Policy
from ..contracts.trainer import Trainer
from ..types import Action, Checkpoint, Obs
from ..registry import register
from .bc_torch import _resolve_device
from .chunking import chunk_actions, split_episodes
from .encoding import (
    ENCODING_VERSION,
    action_to_bits,
    fit_normalizer,
    flatten_obs,
    normalize,
    obs_order,
)

# LeRobot 无图像时强制要求 environment_state；而 VAE 又以 state 为条件，且各版本源码都会直接
# 读取 observation.state（即使没声明）。所以同一份状态向量两个键都给。
_ENV_STATE = "observation.environment_state"
_STATE = "observation.state"
# 训练目标是 0/1，以中点为按下阈值
_PRESS_THRESHOLD = 0.5


def _import_act():
    """返回 (ACTConfig, ACTPolicy, types 模块)，兼容 LeRobot 新旧包路径。"""
    try:
        import lerobot
    except ImportError as e:
        raise ImportError("act_lerobot 需要 LeRobot：请先 `pip install lerobot`") from e
    del lerobot
    try:
        from lerobot.configs import types
        from lerobot.policies.act.configuration_act import ACTConfig
        from lerobot.policies.act.modeling_act import ACTPolicy
    except ModuleNotFoundError as e:
        # 仅当新路径本身不存在（旧版）才回退；缺其它依赖时如实抛出
        if not (e.name or "").startswith("lerobot.policies"):
            raise
        from lerobot.configs import types
        from lerobot.common.policies.act.configuration_act import ACTConfig
        from lerobot.common.policies.act.modeling_act import ACTPolicy
    return ACTConfig, ACTPolicy, types


def _obs_batch(x) -> dict:
    return {_ENV_STATE: x, _STATE: x}


def _build_act(n_feat: int, n_act: int, arch: dict, device: str,
               n_action_steps: int = 1, temporal_ensemble_coeff: float | None = None):
    ACTConfig, ACTPolicy, types = _import_act()
    identity = types.NormalizationMode.IDENTITY
    config = ACTConfig(
        device=device,
        input_features={
            _ENV_STATE: types.PolicyFeature(type=types.FeatureType.ENV, shape=(n_feat,)),
            _STATE: types.PolicyFeature(type=types.FeatureType.STATE, shape=(n_feat,))},
        output_features={
            "action": types.PolicyFeature(type=types.FeatureType.ACTION, shape=(n_act,))},
        normalization_mapping={k: identity for k in ("VISUAL", "STATE", "ENV", "ACTION")},
        pretrained_backbone_weights=None,   # 无图像输入，不下载 ResNet 权重
        n_action_steps=n_action_steps,
        temporal_ensemble_coeff=temporal_ensemble_coeff,
        **arch,
    )
    return ACTPolicy(config).to(device)


@register("trainer", "act_lerobot")
class ACTLeRobotTrainer(Trainer):
    def fit(self, dataset: Buffer, cfg: dict) -> Checkpoint:
        import torch

        epochs = int(cfg.get("epochs", 40))
        lr = float(cfg.get("lr", 1e-3))
        batch = int(cfg.get("batch_size", 64))
        device = _resolve_device(cfg.get("device", "auto"))
        out_dir = cfg.get("out_dir", "runs")
        seed = int(cfg.get("seed", 0))
        # 默认值按本项目的小观测(4 维)缩小；LeRobot 原默认(512 维/100 步)面向双臂图像任务
        arch = {
            "chunk_size": int(cfg.get("chunk_size", 8)),
            "dim_model": int(cfg.get("dim_model", 64)),
            "n_heads": int(cfg.get("n_heads", 4)),
            "dim_feedforward": int(cfg.get("dim_feedforward", 128)),
            "n_encoder_layers": int(cfg.get("n_encoder_layers", 2)),
            "n_decoder_layers": int(cfg.get("n_decoder_layers", 1)),
            "n_vae_encoder_layers": int(cfg.get("n_vae_encoder_layers", 2)),
            "latent_dim": int(cfg.get("latent_dim", 8)),
            "use_vae": bool(cfg.get("use_vae", True)),
            "kl_weight": float(cfg.get("kl_weight", 10.0)),
            "dropout": float(cfg.get("dropout", 0.1)),
        }

        data = dataset.all()
        if not data:
            raise ValueError("空数据集，无法训练")
        for t in data:
            if any(x not in (0, 1) for x in t.action):
                raise ValueError(f"act_lerobot 目前只支持 0/1 按键动作，收到 {t.action}")
        os.makedirs(out_dir, exist_ok=True)
        torch.manual_seed(seed)

        order = obs_order(data[0].obs)
        episodes = split_episodes(data)
        Xraw, Y, P = [], [], []
        for ep in episodes:
            chunks, pads = chunk_actions([action_to_bits(t.action) for t in ep], arch["chunk_size"])
            Xraw += [flatten_obs(t.obs, order) for t in ep]
            Y += chunks
            P += pads
        feat_min, feat_scale = fit_normalizer(Xraw)
        X = [normalize(x, feat_min, feat_scale) for x in Xraw]
        n_feat, n_act = len(X[0]), len(Y[0][0])

        xt = torch.tensor(X, dtype=torch.float32, device=device)
        yt = torch.tensor(Y, dtype=torch.float32, device=device)
        pt = torch.tensor(P, dtype=torch.bool, device=device)
        n = xt.shape[0]

        model = _build_act(n_feat, n_act, arch, device)
        opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)

        history = []
        for ep_i in range(epochs):
            model.train()
            perm = torch.randperm(n, device=device)
            total = 0.0
            for s in range(0, n, batch):
                bi = perm[s:s + batch]
                loss, _ = model.forward(
                    {**_obs_batch(xt[bi]), "action": yt[bi], "action_is_pad": pt[bi]})
                opt.zero_grad()
                loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(), 10.0)
                opt.step()
                total += loss.item() * len(bi)
            acc, chunk_acc = _accuracy(model, xt, yt, pt)
            history.append({"epoch": ep_i, "loss": round(total / n, 4),
                            "acc": round(acc, 4), "chunk_acc": round(chunk_acc, 4)})

        path = os.path.join(out_dir, f"act_lerobot_{int(time.time())}.pt")
        torch.save({
            "kind": "act_lerobot",
            "encoding_version": ENCODING_VERSION,
            "order": order,
            "feat_min": feat_min,
            "feat_scale": feat_scale,
            "n_actions": n_act,
            "arch": arch,
            "state_dict": model.state_dict(),
            "history": history,
        }, path)
        return Checkpoint(path=path, meta={
            "trainer": "act_lerobot",
            "num_samples": n,
            "num_episodes": len(episodes),
            "chunk_size": arch["chunk_size"],
            "epochs": epochs,
            "device": device,
            "final_loss": history[-1]["loss"],
            # 与 bc_linear/bc_torch 同口径：训练集上「当前这一步」的按键准确率
            "final_acc": history[-1]["acc"],
            # 整个动作块（不计补齐）的准确率
            "final_chunk_acc": history[-1]["chunk_acc"],
        })


def _accuracy(model, xt, yt, pt, batch: int = 1024) -> tuple[float, float]:
    """推理模式（VAE 潜变量取 0）下的（首步准确率, 整块准确率）。"""
    import torch
    model.eval()
    hits = []
    with torch.no_grad():
        for s in range(0, xt.shape[0], batch):
            pred = model.model(_obs_batch(xt[s:s + batch]))[0]
            hits.append((pred > _PRESS_THRESHOLD) == (yt[s:s + batch] > _PRESS_THRESHOLD))
    hit = torch.cat(hits).float()
    return hit[:, 0].mean().item(), hit[~pt].mean().item()


@register("policy", "act_lerobot")
class ACTLeRobotPolicy(Policy):
    """n_action_steps：每次预测后连续执行几步再重新看观测（1 = 每步都重新决策，反应最快）。

    temporal_ensemble_coeff：时间集成系数（ACT 论文用 0.01），动作更平滑但反应变慢；
    启用时 n_action_steps 必须为 1。
    """

    def __init__(self, action_space=None, device: str = "auto",
                 n_action_steps: int = 1, temporal_ensemble_coeff: float | None = None):
        self.action_space = action_space
        self._device_pref = device
        self._n_action_steps = int(n_action_steps)
        self._ensemble = temporal_ensemble_coeff
        self._loaded = False

    def load(self, path: str) -> None:
        import torch
        device = _resolve_device(self._device_pref)
        blob = torch.load(path, map_location=device, weights_only=True)
        if blob.get("kind") != "act_lerobot":
            raise ValueError(f"不是 act_lerobot 的 checkpoint：kind={blob.get('kind')!r}")
        if blob.get("encoding_version") != ENCODING_VERSION:
            raise ValueError(
                f"编码版本不符：{blob.get('encoding_version')} != {ENCODING_VERSION}"
            )
        self.order = [tuple(o) for o in blob["order"]]
        self.feat_min = blob["feat_min"]
        self.feat_scale = blob["feat_scale"]
        self.device = device
        self.model = _build_act(
            len(self.feat_min), blob["n_actions"], blob["arch"], device,
            n_action_steps=self._n_action_steps, temporal_ensemble_coeff=self._ensemble)
        self.model.load_state_dict(blob["state_dict"])
        self.model.eval()
        self._loaded = True

    def reset(self) -> None:
        """清空动作队列：上一回合没执行完的动作不能带进下一回合。"""
        if self._loaded:
            self.model.reset()

    def act(self, obs: Obs) -> Action:
        import torch
        if not self._loaded:
            raise RuntimeError("ACTLeRobotPolicy 未加载权重，请先 load(checkpoint)")
        x = normalize(flatten_obs(obs, self.order), self.feat_min, self.feat_scale)
        out = self.model.select_action(
            _obs_batch(torch.tensor([x], dtype=torch.float32, device=self.device)))
        return (out[0] > _PRESS_THRESHOLD).int().tolist()
