"""编码契约（单一真源，带版本）：观测 Dict ↔ 特征向量；动作 ↔ 位。

本地/网络/VLA 都复用。破坏性变更须升 ENCODING_VERSION。
约定：Dict 观测按 **键名排序** 展平，每个值视为 list 拼接。动作为 MultiBinary(10) 的 0/1 列表。
"""

from __future__ import annotations

ENCODING_VERSION = "1.0"


def obs_order(obs: dict) -> list[tuple[str, int]]:
    """由一条观测推导稳定的展平顺序 [(key, 该key向量长度), ...]（键名排序）。"""
    order = []
    for k in sorted(obs.keys()):
        v = obs[k]
        n = len(v) if isinstance(v, (list, tuple)) else 1
        order.append((k, n))
    return order


def flatten_obs(obs: dict, order: list[tuple[str, int]]) -> list[float]:
    """按给定顺序把观测展平成特征向量。"""
    vec: list[float] = []
    for k, n in order:
        v = obs[k]
        if not isinstance(v, (list, tuple)):
            v = [v]
        if len(v) != n:
            raise ValueError(f"观测字段 {k} 维度 {len(v)} 与编码顺序 {n} 不符")
        vec.extend(float(x) for x in v)
    return vec


def action_to_bits(action) -> list[int]:
    return [int(x) for x in action]


def bits_to_action(bits: list[int]) -> list[int]:
    return [int(x) for x in bits]


def fit_normalizer(X: list[list[float]]) -> tuple[list[float], list[float]]:
    """由特征矩阵拟合 min/scale（单一真源，供各训练器复用）。"""
    n_feat = len(X[0])
    feat_min = [min(x[j] for x in X) for j in range(n_feat)]
    feat_max = [max(x[j] for x in X) for j in range(n_feat)]
    feat_scale = [(feat_max[j] - feat_min[j]) or 1.0 for j in range(n_feat)]
    return feat_min, feat_scale


def normalize(x: list[float], feat_min: list[float], feat_scale: list[float]) -> list[float]:
    return [(x[j] - feat_min[j]) / feat_scale[j] for j in range(len(x))]
