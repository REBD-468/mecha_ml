"""数据管理层契约：DatasetStore / ArtifactStore / RunStore。

同一批接口可对接本地文件系统（M0 参考实现）或分布式后端（网络 Store，后续里程碑）。
一个实现可同时满足三者（如 LocalDataManager），也可拆成独立服务（分布式部署）。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Iterator

from ..manage.schema import ArtifactRef, DatasetRef, RunRecord
from ..types import Episode


class DatasetStore(ABC):
    """管理轨迹数据集（版本化）。"""

    @abstractmethod
    def put_episode(self, dataset_id: str, episode: Episode) -> None:
        """向某数据集追加一个回合（进入暂存）。"""

    @abstractmethod
    def commit(self, dataset_id: str, version: str | None = None) -> DatasetRef:
        """固化成一个版本，返回带内容哈希的 DatasetRef。"""

    @abstractmethod
    def get_dataset(self, dataset_id: str, version: str | None = None) -> DatasetRef:
        ...

    @abstractmethod
    def list_datasets(self) -> list[DatasetRef]:
        ...

    @abstractmethod
    def load_episodes(self, ref: DatasetRef) -> Iterator[Episode]:
        ...


class ArtifactStore(ABC):
    """管理训练产物（checkpoint/模型），带血缘。"""

    @abstractmethod
    def put(self, artifact_id: str, src_path: str, kind: str, meta: dict) -> ArtifactRef:
        ...

    @abstractmethod
    def get_artifact(self, artifact_id: str, version: str | None = None) -> ArtifactRef:
        ...

    @abstractmethod
    def list_artifacts(self) -> list[ArtifactRef]:
        ...


class RunStore(ABC):
    """管理运行记录（配置 + 契约/插件版本 + 血缘 + 指标）。"""

    @abstractmethod
    def record(self, run: RunRecord) -> None:
        ...

    @abstractmethod
    def get_run(self, run_id: str) -> RunRecord:
        ...

    @abstractmethod
    def list_runs(self) -> list[RunRecord]:
        ...

    @abstractmethod
    def lineage(self, run_id: str) -> dict:
        """展开该 run 的血缘：数据集、产物、父 run 链。"""
