"""mecha_ml — 机甲对战机器学习教学平台（契约层 / M0）。

契约单一真源：`spaces`（Space）、`types`（数据类型）、`data.schema`（数据格式 v1）、
`contracts`（三层接口）、`registry`（插件注册表）。
"""

from .version import __version__, CONTRACT_VERSION

__all__ = ["__version__", "CONTRACT_VERSION"]
