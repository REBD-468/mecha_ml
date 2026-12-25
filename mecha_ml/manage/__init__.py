"""数据管理层：数据集 / 产物 / 运行记录 + 版本 + 血缘。

把机器学习的「轨迹(数据集)、产物(checkpoint/模型)、二次开发插件版本」统一纳入管理，
并以 lineage 串联：数据集版本 → 训练 run → 产物 → 评估。保证可复现、防契约/插件漂移。

本地参考实现见 local_store.py；分布式后端（网络 Store）在后续里程碑按同接口替换。
"""

from .schema import (
    VersionInfo,
    DatasetRef,
    ArtifactRef,
    PluginVersion,
    RunRecord,
    new_run_id,
    capture_plugins,
    file_hash,
)

__all__ = [
    "VersionInfo",
    "DatasetRef",
    "ArtifactRef",
    "PluginVersion",
    "RunRecord",
    "new_run_id",
    "capture_plugins",
    "file_hash",
]
