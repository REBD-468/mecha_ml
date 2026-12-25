"""插件注册表 —— 两级 × 两语言二次开发的统一入口。

- 任一阶段/环境/流程按 `category + name` 注册，按名解析。
- `kind` 声明实现形态：
    * python   —— 纯 Python 实现（import 即用）
    * pybind11 —— C++ 编译成的 Python 扩展模块（import 后与 python 同路解析）
    * native   —— 不经 Python 宿主的 C++ 共享库（.dll/.so），由 loader 跨 C-ABI 加载
- M0：python / pybind11 可用；native 的 loader 是 M1+ 的扩展点（此处给出清晰占位）。
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Callable


class Kind(str, Enum):
    PYTHON = "python"
    PYBIND11 = "pybind11"
    NATIVE = "native"


CATEGORIES = (
    "env",
    "policy",
    "trainer",
    "buffer",
    "reward",
    "collector",
    "evaluator",
    "pipeline",
    # 数据管理层（数据集 / 产物 / 运行记录）—— 可对接本地或分布式后端
    "dataset_store",
    "artifact_store",
    "run_store",
)

_REGISTRY: dict[str, dict[str, dict]] = {c: {} for c in CATEGORIES}


def register(category: str, name: str, kind: Kind | str = Kind.PYTHON) -> Callable:
    """装饰器：把一个工厂（类或可调用）登记到注册表。

    用法：
        @register("policy", "random")
        class RandomPolicy(Policy): ...
    """
    if category not in _REGISTRY:
        raise ValueError(f"未知 category: {category!r}；合法: {CATEGORIES}")
    kind = Kind(kind)

    def deco(factory):
        if name in _REGISTRY[category]:
            raise ValueError(f"重复注册 {category}/{name}")
        _REGISTRY[category][name] = {"factory": factory, "kind": kind}
        return factory

    return deco


def build(category: str, name: str, **kwargs) -> Any:
    """按名构造实例。python/pybind11 直接调用工厂；native 走 C-ABI loader（M0 未实现）。"""
    entry = _get(category, name)
    kind: Kind = entry["kind"]
    factory = entry["factory"]
    if kind in (Kind.PYTHON, Kind.PYBIND11):
        return factory(**kwargs)
    if kind == Kind.NATIVE:
        raise NotImplementedError(
            f"native(.dll) 加载器是 M1+ 扩展点；{category}/{name} 如需进程内运行，"
            "请改用 pybind11 形态。参见 native/README.md。"
        )
    raise ValueError(f"未知 kind: {kind}")


def available(category: str | None = None) -> dict:
    """列出已注册项（供 CLI / 诊断用）。"""
    if category is None:
        return {c: {n: e["kind"].value for n, e in d.items()} for c, d in _REGISTRY.items()}
    return {n: e["kind"].value for n, e in _get_cat(category).items()}


def _get_cat(category: str) -> dict:
    if category not in _REGISTRY:
        raise ValueError(f"未知 category: {category!r}")
    return _REGISTRY[category]


def _get(category: str, name: str) -> dict:
    cat = _get_cat(category)
    if name not in cat:
        raise KeyError(
            f"{category} 下没有 {name!r}；已注册: {list(cat)}"
        )
    return cat[name]
