"""B2+ 验收：LeRobot ACT 接入。Windows N 卡机上同时确认 GPU 训练。

    cd d:/projects/VRAST/mecha_ml
    python accept_act.py            # 需已安装 torch 与 lerobot
"""

from __future__ import annotations

import os
import sys
import tempfile
import time
import traceback

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

try:
    import lerobot
    import torch
except ImportError as e:
    print(f"缺少依赖：{e}。请在 lerobot 环境里运行（pip install lerobot）。")
    sys.exit(2)

from mecha_ml import builtin  # noqa: E402,F401
from mecha_ml.manage.http_server import DataNodeServer  # noqa: E402
from mecha_ml.registry import build  # noqa: E402

_results: list[tuple[str, bool, str]] = []
_tmp = tempfile.TemporaryDirectory()
_ck = None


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


def _collect(seed, n):
    env = build("env", "mock", max_steps=60, seed=seed)
    buf = build("buffer", "memory")
    for e in build("collector", "rollout").collect(
            env, lambda o: env.read_teleop(),
            {"episodes": n, "max_steps": 60, "source": "teleop"}):
        buf.extend(e)
    return buf


def _policy(**kw):
    pol = build("policy", "act_lerobot", **kw)
    pol.load(_ck.path)
    return pol


@check("ACT 训练（模仿准确率 > 0.9）")
def _():
    global _ck
    t0 = time.time()
    _ck = build("trainer", "act_lerobot").fit(
        _collect(0, 40), {"device": "auto", "out_dir": _tmp.name})
    m = _ck.meta
    assert m["final_acc"] > 0.9, m
    return (f"device={m['device']} 首步准确率={m['final_acc']} 整块准确率={m['final_chunk_acc']} "
            f"用时={time.time() - t0:.1f}s")


@check("留出回合上的准确率 > 0.9（没背答案）")
def _():
    pol = _policy()
    hits = [a == b for t in _collect(999, 20).all() for a, b in zip(pol.act(t.obs), t.action)]
    acc = sum(hits) / len(hits)
    assert acc > 0.9, acc
    return f"{acc:.4f}"


@check("三种执行方式都能对战")
def _():
    out = []
    for label, kw in (("每步重决策", {}), ("整块执行", {"n_action_steps": 8}),
                      ("时间集成", {"temporal_ensemble_coeff": 0.01})):
        m = build("evaluator", "winrate").evaluate(
            _policy(**kw), build("env", "mock", max_steps=60, seed=123), 50)
        out.append(f"{label} 胜率={m['win_rate']:.2f}")
    return "；".join(out)


@check("llm_route 全程走 HTTP DataNode（训练/流程代码零改动）")
def _():
    srv = DataNodeServer(root=os.path.join(_tmp.name, "node"), host="127.0.0.1", port=0)
    srv.start_background()
    try:
        base = f"http://127.0.0.1:{srv.port}"
        res = build("pipeline", "llm_route").run(
            build("env", "mock", max_steps=50, seed=0), {
                "manage": {"store": "http", "base_url": base,
                           "dataset_id": "kid1", "artifact_id": "act1"},
                "collect": {"actor": "teleop", "cfg": {"episodes": 4, "source": "teleop"}},
                "train": {"trainer": "act_lerobot",
                          "cfg": {"epochs": 2, "out_dir": _tmp.name}},
                "policy": {"name": "act_lerobot"},
                "eval": {"n": 2},
            })
        store = build("artifact_store", "http", base_url=base)
        assert any("trainer/act_lerobot" in p for p in store.lineage(res["run_id"])["plugins"])
        pulled = os.path.join(_tmp.name, "pulled.pt")
        store.fetch_artifact("act1", pulled)
        build("policy", "act_lerobot").load(pulled)
    finally:
        srv.stop()
    return "产物上传→下载→重新加载成功，血缘含 trainer/act_lerobot"


def main() -> int:
    cuda = torch.cuda.is_available()
    print("=" * 64)
    print(" B2+ 验收 · LeRobot ACT  —  Python", ".".join(map(str, sys.version_info[:3])))
    print(f" lerobot {lerobot.__version__} | torch {torch.__version__} | "
          f"设备: {torch.cuda.get_device_name(0) if cuda else 'CPU'}")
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
    if not cuda:
        print("提示：本次用的是 CPU。有 N 卡却显示 CPU，说明装的是 CPU 版 torch。")
    _tmp.cleanup()
    return 0 if passed == len(_results) else 1


if __name__ == "__main__":
    sys.exit(main())
