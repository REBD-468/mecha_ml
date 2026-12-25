"""M1.5(A) 验收：网络版 DataNode（HTTP）端到端——回环启动，不依赖 Mac。

    cd d:/projects/VRAST/mecha_ml
    python accept_a.py
"""

from __future__ import annotations

import os
import sys
import tempfile
import traceback

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

from mecha_ml import builtin  # noqa: E402,F401
from mecha_ml.registry import build  # noqa: E402
from mecha_ml.manage.http_server import DataNodeServer  # noqa: E402

_results: list[tuple[str, bool, str]] = []


def check(name):
    def deco(fn):
        try:
            _results.append((name, True, str(fn() or "")))
        except Exception as e:  # noqa: BLE001
            _results.append((name, False, f"{type(e).__name__}: {e}"))
            if os.environ.get("ACCEPT_VERBOSE"):
                traceback.print_exc()
        return fn
    return deco


_tmp = tempfile.TemporaryDirectory()
_srv = DataNodeServer(root=os.path.join(_tmp.name, "node"), host="127.0.0.1", port=0).start_background()
BASE = f"http://127.0.0.1:{_srv.port}"


@check("DataNode 健康检查")
def _():
    c = build("dataset_store", "http", base_url=BASE)
    import urllib.request, json
    with urllib.request.urlopen(BASE + "/health") as r:
        h = json.loads(r.read())
    assert h["ok"] and h["protocol"] == "1.0"
    return "health ok, protocol=1.0"


@check("端到端：llm_route + bc_linear 全程走 HTTP 数据管理")
def _():
    env = build("env", "mock", max_steps=50, seed=0)
    res = build("pipeline", "llm_route").run(env, {
        "manage": {"store": "http", "base_url": BASE, "dataset_id": "kid1", "artifact_id": "pol1"},
        "collect": {"collector": "rollout", "actor": "teleop",
                    "cfg": {"episodes": 6, "max_steps": 50, "source": "teleop"}},
        "buffer": {"name": "memory", "params": {}},
        "train": {"trainer": "bc_linear", "cfg": {"epochs": 20, "lr": 0.2, "out_dir": _tmp.name}},
        "policy": {"name": "bc_linear", "params": {}},
        "eval": {"evaluator": "winrate", "n": 5},
    })
    assert "run_id" in res
    global _RUN
    _RUN = res["run_id"]
    return f"run={_RUN[:10]}… 数据集/产物/运行记录已入网络 DataNode"


@check("经 HTTP 读回数据集/产物/血缘(含插件与契约版本)")
def _():
    c = build("run_store", "http", base_url=BASE)
    lin = c.lineage(_RUN)
    assert lin["dataset"] and lin["artifact"]
    assert lin["contract_version"] == "1.0"
    assert any("trainer/bc_linear" in p for p in lin["plugins"])
    return "血缘链(数据集→产物)+插件版本+契约版本齐全"


@check("二进制产物：分块上传/下载 + 内容寻址(字节级一致)")
def _():
    c = build("artifact_store", "http", base_url=BASE)
    src = os.path.join(_tmp.name, "model.bin")
    payload = os.urandom(300_000)
    with open(src, "wb") as f:
        f.write(payload)
    ref = c.put("m1", src, kind="checkpoint", meta={"trainer": "x"})
    assert ref.version.content_hash
    dst = os.path.join(_tmp.name, "pulled.bin")
    c.fetch_artifact("m1", dst)
    with open(dst, "rb") as f:
        assert f.read() == payload
    return f"300KB blob 往返一致，hash={ref.version.content_hash}"


def main() -> int:
    print("=" * 64)
    print(" M1.5(A) 验收 · 网络版 DataNode  —  Python", ".".join(map(str, sys.version_info[:3])))
    print(f" DataNode: {BASE}")
    print("=" * 64)
    passed = 0
    for name, ok, detail in _results:
        print(f"[{'PASS' if ok else 'FAIL'}] {name}")
        if detail:
            print(f"       {detail}")
        passed += ok
    print("-" * 64)
    print(f" 结果：{passed}/{len(_results)} 通过")
    print("=" * 64)
    print("部署：在 Mac Pro 上 `python -m mecha_ml.manage.http_server --root <目录> --host 0.0.0.0 --port 50201`")
    _srv.stop()
    _tmp.cleanup()
    return 0 if passed == len(_results) else 1


if __name__ == "__main__":
    sys.exit(main())
