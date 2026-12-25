"""M1.5：网络版 DataNode（HTTP）端到端 —— 回环启动服务，不依赖真机。"""

from __future__ import annotations

import os

from mecha_ml import builtin  # noqa: F401
from mecha_ml.registry import build
from mecha_ml.manage.http_server import DataNodeServer


def _server(tmp_path):
    return DataNodeServer(root=str(tmp_path / "node"), host="127.0.0.1", port=0).start_background()


def test_http_pipeline_and_lineage(tmp_path):
    srv = _server(tmp_path)
    try:
        base = f"http://127.0.0.1:{srv.port}"
        env = build("env", "mock", max_steps=50, seed=0)
        pipe = build("pipeline", "llm_route")
        res = pipe.run(env, {
            "manage": {"store": "http", "base_url": base,
                       "dataset_id": "kid1", "artifact_id": "pol1"},
            "collect": {"collector": "rollout", "actor": "teleop",
                        "cfg": {"episodes": 6, "max_steps": 50, "source": "teleop"}},
            "buffer": {"name": "memory", "params": {}},
            "train": {"trainer": "bc_linear", "cfg": {"epochs": 20, "lr": 0.2, "out_dir": str(tmp_path)}},
            "policy": {"name": "bc_linear", "params": {}},
            "eval": {"evaluator": "winrate", "n": 5},
        })
        assert "run_id" in res

        # 经 HTTP 读回数据集/产物/血缘
        client = build("dataset_store", "http", base_url=base)
        assert len(client.list_datasets()) == 1
        assert len(client.list_artifacts()) == 1
        lin = client.lineage(res["run_id"])
        assert lin["dataset"] and lin["artifact"]
        assert any("trainer/bc_linear" in p for p in lin["plugins"])
    finally:
        srv.stop()


def test_http_blob_roundtrip(tmp_path):
    srv = _server(tmp_path)
    try:
        base = f"http://127.0.0.1:{srv.port}"
        client = build("artifact_store", "http", base_url=base)
        # 造一个"大"二进制产物，验证分块上传/下载 + 内容寻址
        src = tmp_path / "model.bin"
        payload = os.urandom(300_000)
        src.write_bytes(payload)
        ref = client.put("m1", str(src), kind="checkpoint", meta={"trainer": "x"})
        assert ref.version.content_hash  # 内容寻址
        dst = tmp_path / "pulled.bin"
        client.fetch_artifact("m1", str(dst))
        assert dst.read_bytes() == payload  # 字节级一致
    finally:
        srv.stop()
