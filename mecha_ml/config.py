"""配置加载：JSON（零依赖）或 YAML（需 pyyaml）。

契约：配置是一个普通 dict，由 CLI/Pipeline 解释。示例见 configs/。
"""

from __future__ import annotations

import json


def load_config(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    if path.endswith((".yaml", ".yml")):
        try:
            import yaml  # type: ignore
        except ImportError as e:
            raise RuntimeError(
                "读取 .yaml 需要 pyyaml；请 `pip install pyyaml` 或改用 .json 配置。"
            ) from e
        return yaml.safe_load(text)
    return json.loads(text)
