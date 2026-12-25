"""网络版 DataNode 客户端：用 HTTP 实现三类 Store 契约（标准库 urllib，零三方依赖）。

注册为 dataset_store/artifact_store/run_store = "http"。与 LocalDataManager 同契约，
Pipeline 与训练侧零改动即可从本地切到网络（见 docs/DISTRIBUTED.md / DEPLOYMENT.md）。
"""

from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request
from typing import Iterator

from ..contracts.manage import ArtifactStore, DatasetStore, RunStore
from ..data.schema import episode_to_record, record_to_episode
from ..types import Episode
from ..registry import register
from .schema import (
    ArtifactRef,
    DatasetRef,
    RunRecord,
    artifact_ref_from_dict,
    dataset_ref_from_dict,
    run_record_from_dict,
    to_dict,
)

CHUNK = 65536


@register("dataset_store", "http")
@register("artifact_store", "http")
@register("run_store", "http")
class HttpDataManager(DatasetStore, ArtifactStore, RunStore):
    def __init__(self, base_url: str | None = None, host: str = "127.0.0.1",
                 port: int = 50201, timeout: float = 30.0):
        self.base = (base_url or f"http://{host}:{port}").rstrip("/")
        self.timeout = timeout

    # ---- HTTP 原语 ----
    def _url(self, path: str, **q) -> str:
        qs = "?" + urllib.parse.urlencode({k: v for k, v in q.items() if v is not None}) if q else ""
        return f"{self.base}{path}{qs}"

    def _get_json(self, path: str, **q):
        with urllib.request.urlopen(self._url(path, **q), timeout=self.timeout) as r:
            return json.loads(r.read().decode("utf-8"))

    def _post_json(self, path: str, obj, **q):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(self._url(path, **q), data=data, method="POST",
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            return json.loads(r.read().decode("utf-8"))

    # ---- DatasetStore ----
    def put_episode(self, dataset_id: str, episode: Episode) -> None:
        self._post_json(f"/datasets/{urllib.parse.quote(dataset_id)}/episodes",
                        episode_to_record(episode))

    def commit(self, dataset_id: str, version: str | None = None) -> DatasetRef:
        d = self._post_json(f"/datasets/{urllib.parse.quote(dataset_id)}/commit", {},
                            version=version)
        return dataset_ref_from_dict(d)

    def get_dataset(self, dataset_id: str, version: str | None = None) -> DatasetRef:
        return dataset_ref_from_dict(
            self._get_json(f"/datasets/{urllib.parse.quote(dataset_id)}", version=version))

    def list_datasets(self) -> list[DatasetRef]:
        return [dataset_ref_from_dict(d) for d in self._get_json("/datasets")]

    def load_episodes(self, ref: DatasetRef) -> Iterator[Episode]:
        recs = self._get_json(f"/datasets/{urllib.parse.quote(ref.dataset_id)}/episodes",
                              version=ref.version.version)
        for rec in recs:
            yield record_to_episode(rec)

    # ---- ArtifactStore（二进制 blob + 分块流式上传 + 内容寻址）----
    def put(self, artifact_id: str, src_path: str, kind: str, meta: dict) -> ArtifactRef:
        size = os.path.getsize(src_path)
        url = self._url(f"/artifacts/{urllib.parse.quote(artifact_id)}",
                        kind=kind, meta=json.dumps(meta, ensure_ascii=False),
                        filename=os.path.basename(src_path))
        with open(src_path, "rb") as f:                      # 以文件对象流式上传
            req = urllib.request.Request(url, data=f, method="POST",
                                         headers={"Content-Type": "application/octet-stream",
                                                  "Content-Length": str(size)})
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return artifact_ref_from_dict(json.loads(r.read().decode("utf-8")))

    def get_artifact(self, artifact_id: str, version: str | None = None) -> ArtifactRef:
        return artifact_ref_from_dict(
            self._get_json(f"/artifacts/{urllib.parse.quote(artifact_id)}", version=version))

    def list_artifacts(self) -> list[ArtifactRef]:
        return [artifact_ref_from_dict(d) for d in self._get_json("/artifacts")]

    def fetch_artifact(self, artifact_id: str, dst_path: str,
                       version: str | None = None) -> str:
        """把产物 blob 分块下载到本地（供 learner/部署拉取）。返回本地路径。"""
        url = self._url(f"/artifacts/{urllib.parse.quote(artifact_id)}/blob", version=version)
        with urllib.request.urlopen(url, timeout=self.timeout) as r, open(dst_path, "wb") as out:
            for chunk in iter(lambda: r.read(CHUNK), b""):
                out.write(chunk)
        return dst_path

    # ---- RunStore ----
    def record(self, run: RunRecord) -> None:
        self._post_json("/runs", to_dict(run))

    def get_run(self, run_id: str) -> RunRecord:
        return run_record_from_dict(self._get_json(f"/runs/{urllib.parse.quote(run_id)}"))

    def list_runs(self) -> list[RunRecord]:
        return [run_record_from_dict(d) for d in self._get_json("/runs")]

    def lineage(self, run_id: str) -> dict:
        return self._get_json(f"/runs/{urllib.parse.quote(run_id)}/lineage")
