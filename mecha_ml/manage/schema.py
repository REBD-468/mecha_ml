"""数据管理层的元数据 schema（单一真源）。

- VersionInfo   版本（语义号 + 内容哈希 + 时间），内容哈希保证可复现、防漂移。
- DatasetRef    数据集引用（轨迹集合 + 格式版本 + 场景 id）。
- ArtifactRef   产物引用（checkpoint/模型/onnx…）+ 血缘（由哪个 run、基于哪个数据集）。
- PluginVersion 二次开发插件版本（名/类别/kind/版本/内容哈希）。
- RunRecord     一次运行记录：配置 + 契约版本 + 所用插件版本 + 数据集/产物 + 指标 + 父 run。
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import inspect
import os
import uuid
from dataclasses import asdict, dataclass, field

__all__ = [
    "VersionInfo", "DatasetRef", "ArtifactRef", "PluginVersion", "RunRecord",
    "new_run_id", "capture_plugins", "file_hash", "text_hash",
    "to_dict", "dataset_ref_from_dict", "artifact_ref_from_dict", "run_record_from_dict",
]


def _now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat()


def new_run_id() -> str:
    return "run_" + uuid.uuid4().hex[:12]


def file_hash(path: str) -> str:
    """文件内容 sha256（短）。"""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


@dataclass
class VersionInfo:
    version: str = "0.0.0"        # 语义版本（人工/自动）
    content_hash: str = ""        # 内容哈希（可复现锚点）
    created_at: str = field(default_factory=_now_iso)


@dataclass
class DatasetRef:
    dataset_id: str
    version: VersionInfo
    num_episodes: int
    num_frames: int
    path: str
    format_version: str           # 数据格式版本（见 data/schema.py）
    scene_id: str = ""
    ext: dict = field(default_factory=dict)


@dataclass
class ArtifactRef:
    artifact_id: str
    kind: str                     # checkpoint / model / onnx / ...
    version: VersionInfo
    path: str
    trainer: str = ""
    # --- 血缘 ---
    produced_by_run: str = ""     # 由哪个 run 产生
    trained_on_dataset: str = ""  # 基于哪个数据集(dataset_id@version)
    ext: dict = field(default_factory=dict)


@dataclass
class PluginVersion:
    category: str
    name: str
    kind: str = "python"          # python / pybind11 / native
    version: str = "0.0.0"
    content_hash: str = ""


@dataclass
class RunRecord:
    run_id: str
    created_at: str
    contract_version: str         # 契约版本（防接口漂移）
    pipeline: str
    config: dict
    metrics: dict = field(default_factory=dict)
    dataset: DatasetRef | None = None
    artifact: ArtifactRef | None = None
    plugins: list[PluginVersion] = field(default_factory=list)
    parent_run: str = ""          # 血缘：后训练基于哪个 run
    ext: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


# ---- 跨进程/跨机器的（反）序列化（单一真源，HTTP 与本地 Store 共用）----
def to_dict(obj) -> dict:
    return asdict(obj)


def dataset_ref_from_dict(d: dict) -> DatasetRef:
    d = dict(d)
    d["version"] = VersionInfo(**d["version"])
    return DatasetRef(**d)


def artifact_ref_from_dict(d: dict) -> ArtifactRef:
    d = dict(d)
    d["version"] = VersionInfo(**d["version"])
    return ArtifactRef(**d)


def run_record_from_dict(d: dict) -> RunRecord:
    ds = d.get("dataset")
    art = d.get("artifact")
    return RunRecord(
        run_id=d["run_id"],
        created_at=d["created_at"],
        contract_version=d["contract_version"],
        pipeline=d["pipeline"],
        config=d.get("config", {}),
        metrics=d.get("metrics", {}),
        dataset=dataset_ref_from_dict(ds) if ds else None,
        artifact=artifact_ref_from_dict(art) if art else None,
        plugins=[PluginVersion(**p) for p in d.get("plugins", [])],
        parent_run=d.get("parent_run", ""),
        ext=d.get("ext", {}),
    )


def capture_plugins(selections: list[tuple[str, str]]) -> list[PluginVersion]:
    """根据 (category, name) 列表，从注册表抓取插件版本信息（含内容哈希）。

    - 版本号取工厂的 __version__（无则 0.0.0）。
    - 内容哈希：python 取源码文本哈希；pybind11/native 取其模块文件哈希（尽力而为）。
    """
    from ..registry import _get  # 内部查询

    out: list[PluginVersion] = []
    for category, name in selections:
        try:
            entry = _get(category, name)
        except KeyError:
            continue
        factory = entry["factory"]
        kind = entry["kind"].value
        version = str(getattr(factory, "__version__", "0.0.0"))
        content_hash = ""
        try:
            src = inspect.getsource(factory)
            content_hash = text_hash(src)
        except (OSError, TypeError):
            # 编译型插件：尝试哈希其模块文件
            mod = getattr(factory, "__module__", None)
            try:
                import sys

                f = getattr(sys.modules.get(mod), "__file__", None)
                if f and os.path.isfile(f):
                    content_hash = file_hash(f)
            except Exception:  # noqa: BLE001
                content_hash = ""
        out.append(
            PluginVersion(
                category=category, name=name, kind=kind,
                version=version, content_hash=content_hash,
            )
        )
    return out
