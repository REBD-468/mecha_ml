"""Space 抽象 —— 观测/动作空间的「单一真源」。

模态无关：离散按键（MultiBinary）、离散类别（Discrete）、连续关节角（Box）、
组合观测（Dict）共用一套语义，与 gymnasium 对齐。

关键：`to_spec()/from_spec()` 定义了一个**语言中立的序列化规格**。
C++ 侧（native/include/mecha_ml/spaces.h）按同一规格解析，保证两语言对齐。
"""

from __future__ import annotations

import random
from abc import ABC, abstractmethod
from typing import Any

_SPACE_TYPES: dict[str, type["Space"]] = {}


def _register_space(name: str):
    def deco(cls: type["Space"]):
        cls.type_name = name
        _SPACE_TYPES[name] = cls
        return cls

    return deco


class Space(ABC):
    """空间基类。实现必须可 (1) 采样 (2) 判定归属 (3) 序列化为中立 spec。"""

    type_name: str = "space"

    @abstractmethod
    def sample(self, rng: random.Random | None = None) -> Any:
        ...

    @abstractmethod
    def contains(self, x: Any) -> bool:
        ...

    @abstractmethod
    def to_spec(self) -> dict:
        """序列化为语言中立规格（含 "type" 键）。"""

    @classmethod
    @abstractmethod
    def _from_spec(cls, spec: dict) -> "Space":
        ...

    @staticmethod
    def from_spec(spec: dict) -> "Space":
        t = spec.get("type")
        if t not in _SPACE_TYPES:
            raise ValueError(f"未知的 space 类型: {t!r}；已知: {list(_SPACE_TYPES)}")
        return _SPACE_TYPES[t]._from_spec(spec)

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.to_spec()})"


@_register_space("discrete")
class Discrete(Space):
    """单个离散类别 0..n-1。"""

    def __init__(self, n: int):
        if n <= 0:
            raise ValueError("Discrete.n 必须为正")
        self.n = int(n)

    def sample(self, rng=None):
        rng = rng or random
        return rng.randrange(self.n)

    def contains(self, x):
        return isinstance(x, int) and 0 <= x < self.n

    def to_spec(self):
        return {"type": "discrete", "n": self.n}

    @classmethod
    def _from_spec(cls, spec):
        return cls(int(spec["n"]))


@_register_space("multibinary")
class MultiBinary(Space):
    """n 个 0/1 位（如游戏的 10 个按键：Fire1-6 + 上下左右）。值为 list[int]。"""

    def __init__(self, n: int):
        if n <= 0:
            raise ValueError("MultiBinary.n 必须为正")
        self.n = int(n)

    def sample(self, rng=None):
        rng = rng or random
        return [rng.randint(0, 1) for _ in range(self.n)]

    def contains(self, x):
        return (
            isinstance(x, (list, tuple))
            and len(x) == self.n
            and all(v in (0, 1) for v in x)
        )

    def to_spec(self):
        return {"type": "multibinary", "n": self.n}

    @classmethod
    def _from_spec(cls, spec):
        return cls(int(spec["n"]))


@_register_space("box")
class Box(Space):
    """连续向量（如关节角 / 观测特征）。1-D，长度为 dim。值为 list[float]。

    low/high 可为标量（广播到所有维）或长度为 dim 的列表。
    """

    def __init__(self, low, high, dim: int):
        self.dim = int(dim)
        self.low = [float(low)] * self.dim if _scalar(low) else [float(v) for v in low]
        self.high = [float(high)] * self.dim if _scalar(high) else [float(v) for v in high]
        if len(self.low) != self.dim or len(self.high) != self.dim:
            raise ValueError("Box low/high 维度与 dim 不一致")

    def sample(self, rng=None):
        rng = rng or random
        return [rng.uniform(lo, hi) for lo, hi in zip(self.low, self.high)]

    def contains(self, x):
        if not isinstance(x, (list, tuple)) or len(x) != self.dim:
            return False
        return all(
            lo - 1e-9 <= float(v) <= hi + 1e-9
            for v, lo, hi in zip(x, self.low, self.high)
        )

    def to_spec(self):
        return {"type": "box", "dim": self.dim, "low": self.low, "high": self.high}

    @classmethod
    def _from_spec(cls, spec):
        return cls(spec["low"], spec["high"], int(spec["dim"]))


@_register_space("dict")
class Dict(Space):
    """命名子空间组合（如 {dist, hp_self, hp_enemy, gauge}）。值为 dict。"""

    def __init__(self, spaces: dict[str, Space]):
        self.spaces = dict(spaces)

    def sample(self, rng=None):
        return {k: s.sample(rng) for k, s in self.spaces.items()}

    def contains(self, x):
        return (
            isinstance(x, dict)
            and set(x) == set(self.spaces)
            and all(self.spaces[k].contains(v) for k, v in x.items())
        )

    def to_spec(self):
        return {
            "type": "dict",
            "spaces": {k: s.to_spec() for k, s in self.spaces.items()},
        }

    @classmethod
    def _from_spec(cls, spec):
        return cls({k: Space.from_spec(v) for k, v in spec["spaces"].items()})


def _scalar(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def flat_dim(space: Space) -> int:
    """把任意空间摊平后的维度（给需要定长向量的算法参考）。"""
    if isinstance(space, Discrete):
        return 1
    if isinstance(space, MultiBinary):
        return space.n
    if isinstance(space, Box):
        return space.dim
    if isinstance(space, Dict):
        return sum(flat_dim(s) for s in space.spaces.values())
    raise TypeError(f"无法摊平的空间: {type(space)}")
