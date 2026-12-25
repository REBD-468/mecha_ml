"""本地文件系统数据管理（参考实现，同时满足三类 Store 契约）。

目录布局：
    <root>/
      datasets/<id>/<version>/episode_*.json + manifest.json
      artifacts/<id>/<version>/<file> + manifest.json
      runs/<run_id>.json

分布式后端（网络 Store）在后续里程碑按同接口替换，调用方与 Pipeline 不变。
"""

from __future__ import annotations

import json
import os
import shutil
from dataclasses import asdict
from typing import Iterator

from ..contracts.manage import ArtifactStore, DatasetStore, RunStore
from ..data.schema import episode_to_record, record_to_episode
from ..manage.schema import (
    ArtifactRef,
    DatasetRef,
    RunRecord,
    VersionInfo,
    run_record_from_dict,
    text_hash,
)
from ..types import Episode
from ..registry import register


def _write_json(path: str, obj) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def _read_json(path: str):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


@register("dataset_store", "local")
@register("artifact_store", "local")
@register("run_store", "local")
class LocalDataManager(DatasetStore, ArtifactStore, RunStore):
    def __init__(self, root: str):
        self.root = root
        self._staging: dict[str, list[Episode]] = {}
        for sub in ("datasets", "artifacts", "runs"):
            os.makedirs(os.path.join(root, sub), exist_ok=True)

    # ---------------- DatasetStore ----------------
    def put_episode(self, dataset_id: str, episode: Episode) -> None:
        self._staging.setdefault(dataset_id, []).append(episode)

    def commit(self, dataset_id: str, version: str | None = None) -> DatasetRef:
        episodes = self._staging.get(dataset_id, [])
        records = [episode_to_record(ep) for ep in episodes]
        blob = json.dumps(records, ensure_ascii=False, sort_keys=True)
        content_hash = text_hash(blob)
        ver = version or content_hash
        ddir = os.path.join(self.root, "datasets", dataset_id, ver)
        os.makedirs(ddir, exist_ok=True)
        for i, rec in enumerate(records):
            _write_json(os.path.join(ddir, f"episode_{i:05d}.json"), rec)

        num_frames = sum(r["num_frames"] for r in records)
        scene_id = ""
        fmt = "1.0"
        if records:
            fmt = records[0].get("format_version", "1.0")
            sc = records[0].get("scene")
            scene_id = (sc or {}).get("scene_id", "")
        ref = DatasetRef(
            dataset_id=dataset_id,
            version=VersionInfo(version=ver, content_hash=content_hash),
            num_episodes=len(records),
            num_frames=num_frames,
            path=ddir,
            format_version=fmt,
            scene_id=scene_id,
        )
        _write_json(os.path.join(ddir, "manifest.json"), asdict(ref))
        self._staging[dataset_id] = []
        return ref

    def get_dataset(self, dataset_id: str, version: str | None = None) -> DatasetRef:
        base = os.path.join(self.root, "datasets", dataset_id)
        ver = version or _latest(base)
        return _ref_from_manifest(os.path.join(base, ver, "manifest.json"), DatasetRef)

    def list_datasets(self) -> list[DatasetRef]:
        return _list_refs(os.path.join(self.root, "datasets"), DatasetRef)

    def load_episodes(self, ref: DatasetRef) -> Iterator[Episode]:
        for name in sorted(os.listdir(ref.path)):
            if name.startswith("episode_") and name.endswith(".json"):
                yield record_to_episode(_read_json(os.path.join(ref.path, name)))

    # ---------------- ArtifactStore ----------------
    def put(self, artifact_id: str, src_path: str, kind: str, meta: dict) -> ArtifactRef:
        from ..manage.schema import file_hash

        content_hash = file_hash(src_path)
        ver = content_hash
        adir = os.path.join(self.root, "artifacts", artifact_id, ver)
        os.makedirs(adir, exist_ok=True)
        dst = os.path.join(adir, os.path.basename(src_path))
        shutil.copy2(src_path, dst)
        ref = ArtifactRef(
            artifact_id=artifact_id,
            kind=kind,
            version=VersionInfo(version=ver, content_hash=content_hash),
            path=dst,
            trainer=meta.get("trainer", ""),
            produced_by_run=meta.get("produced_by_run", ""),
            trained_on_dataset=meta.get("trained_on_dataset", ""),
            ext=meta.get("ext", {}),
        )
        _write_json(os.path.join(adir, "manifest.json"), asdict(ref))
        return ref

    def get_artifact(self, artifact_id: str, version: str | None = None) -> ArtifactRef:
        base = os.path.join(self.root, "artifacts", artifact_id)
        ver = version or _latest(base)
        return _ref_from_manifest(os.path.join(base, ver, "manifest.json"), ArtifactRef)

    def list_artifacts(self) -> list[ArtifactRef]:
        return _list_refs(os.path.join(self.root, "artifacts"), ArtifactRef)

    # ---------------- RunStore ----------------
    def record(self, run: RunRecord) -> None:
        _write_json(os.path.join(self.root, "runs", f"{run.run_id}.json"), run.to_dict())

    def get_run(self, run_id: str) -> RunRecord:
        d = _read_json(os.path.join(self.root, "runs", f"{run_id}.json"))
        return run_record_from_dict(d)

    def list_runs(self) -> list[RunRecord]:
        rdir = os.path.join(self.root, "runs")
        out = []
        for name in sorted(os.listdir(rdir)):
            if name.endswith(".json"):
                out.append(run_record_from_dict(_read_json(os.path.join(rdir, name))))
        return out

    def lineage(self, run_id: str) -> dict:
        run = self.get_run(run_id)
        chain = {
            "run_id": run.run_id,
            "contract_version": run.contract_version,
            "dataset": run.dataset.dataset_id + "@" + run.dataset.version.version
            if run.dataset else None,
            "artifact": run.artifact.artifact_id + "@" + run.artifact.version.version
            if run.artifact else None,
            "plugins": [f"{p.category}/{p.name}@{p.version}#{p.content_hash}" for p in run.plugins],
            "parent_run": run.parent_run or None,
        }
        if run.parent_run:
            chain["parent"] = self.lineage(run.parent_run)
        return chain


# --------- 辅助 ---------
def _latest(base: str) -> str:
    vers = [d for d in os.listdir(base) if os.path.isdir(os.path.join(base, d))]
    if not vers:
        raise FileNotFoundError(base)
    return max(vers, key=lambda d: os.path.getmtime(os.path.join(base, d)))


def _ref_from_manifest(path: str, cls):
    d = _read_json(path)
    d["version"] = VersionInfo(**d["version"])
    return cls(**d)


def _list_refs(base: str, cls) -> list:
    out = []
    if not os.path.isdir(base):
        return out
    for did in sorted(os.listdir(base)):
        ddir = os.path.join(base, did)
        if not os.path.isdir(ddir):
            continue
        ver = _latest(ddir)
        out.append(_ref_from_manifest(os.path.join(ddir, ver, "manifest.json"), cls))
    return out
