"""选择连接哪个 Unity：自带 demo（demo）或本机的游戏工程（local）。

设置来自仓库根目录的 `unity.local.json`（每台设备一份，不进 Git；格式见 `unity.example.json`），
没有这个文件时使用下面的默认值，即连接自带 demo。
"""

from __future__ import annotations

import json
import os

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(REPO_ROOT, "unity.local.json")
TARGETS = ("demo", "local")
DEMO_SCENE_ID = "unity_demo"      # demo 在握手里报告的 scene_id

_DEFAULTS = {
    "target": "demo",
    "editor": "",                 # 留空 = 自动查找 Unity Hub 安装的编辑器
    "demo": {"project": "unity_demo", "host": "127.0.0.1", "port": 50101},
    "local": {"project": "", "host": "127.0.0.1", "port": 50101},
}


def load_unity_config(path: str | None = None) -> dict:
    """默认值 + unity.local.json 的覆盖。写错字段名会直接报错，不会被悄悄忽略。"""
    path = path or CONFIG_PATH
    cfg = json.loads(json.dumps(_DEFAULTS))
    if not os.path.exists(path):
        return cfg
    try:
        with open(path, "r", encoding="utf-8-sig") as f:     # 记事本可能带 BOM
            user = json.load(f)
    except json.JSONDecodeError as e:
        raise ValueError(
            f"{path} 不是合法的 JSON：{e}。提示：Windows 路径请用 / 或 \\\\，例如 D:/games/mecha") from e
    for key, value in user.items():
        if key not in cfg:
            raise ValueError(f"{path} 里有未知字段 {key!r}；可用：{list(cfg)}")
        if isinstance(cfg[key], dict):
            unknown = set(value) - set(cfg[key])
            if unknown:
                raise ValueError(f"{path} 的 {key} 里有未知字段 {sorted(unknown)}；可用：{list(cfg[key])}")
            cfg[key].update(value)
        else:
            cfg[key] = value
    return cfg


def resolve_target(target: str | None = None, path: str | None = None) -> tuple[str, dict]:
    """返回 (目标名, {project, host, port})。target 不填时用配置文件里的选择。"""
    cfg = load_unity_config(path)
    name = target or cfg["target"]
    if name not in TARGETS:
        raise ValueError(f"未知的 Unity 目标 {name!r}；可选：{', '.join(TARGETS)}")
    return name, cfg[name]


def apply_target(run_cfg: dict, target: str | None = None) -> dict:
    """确定运行配置的 Unity 目标，并把其中的 {unity_target} 换成目标名（用于分开存数据集）。

    env 不是 "unity" 的配置原样返回。
    """
    if run_cfg["env"]["name"] != "unity":
        if target:
            raise ValueError("--unity 只能用于 env 为 \"unity\" 的配置（如 configs/unity_bc.json）")
        return run_cfg
    params = run_cfg["env"].get("params", {})
    name, _ = resolve_target(target or params.get("target"))
    out = json.loads(json.dumps(run_cfg).replace("{unity_target}", name))
    out["env"]["params"] = {**params, "target": name}
    return out
