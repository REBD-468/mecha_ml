"""③ 流程契约 Pipeline —— 内置主线，也可被整体替换。

A 级二次开发：第三方实现自己的 Pipeline（如 VLAPipeline），只依赖 FightEnv。
内置 LLMRoutePipeline（builtin/）是其中一个实现。
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from .env import FightEnv


class Pipeline(ABC):
    @abstractmethod
    def run(self, env: FightEnv, cfg: dict) -> dict:
        """在环境上运行完整流程，返回结果字典（指标、产物路径等）。"""
