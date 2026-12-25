"""M2/B2：PyTorch 行为克隆(bc_torch) 确实在学，且不弱于随机。

无 torch 时自动跳过（真·GPU 训练在用户 Windows N 卡上）。
"""

from __future__ import annotations

import pytest

pytest.importorskip("torch")

from mecha_ml import builtin  # noqa: E402,F401
from mecha_ml.registry import build  # noqa: E402


def _collect(env, n=30):
    coll = build("collector", "rollout")
    buf = build("buffer", "memory")
    for e in coll.collect(env, lambda o: env.read_teleop(),
                          {"episodes": n, "max_steps": 60, "source": "teleop"}):
        buf.extend(e)
    return buf


def test_bc_torch_learns(tmp_path):
    env = build("env", "mock", max_steps=60, seed=0)
    buf = _collect(env, 30)
    trainer = build("trainer", "bc_torch")
    ck = trainer.fit(buf, {"epochs": 80, "lr": 0.01, "hidden": 32,
                           "device": "cpu", "out_dir": str(tmp_path)})
    assert ck.meta["final_acc"] > 0.9, ck.meta

    ev = build("evaluator", "winrate")
    pol = build("policy", "bc_torch")
    pol.load(ck.path)
    m_bc = ev.evaluate(pol, build("env", "mock", max_steps=60, seed=0), 40)
    assert m_bc["win_rate"] >= 0.4  # "胜过随机"的对照见 journal/M2.md


def test_bc_torch_device_auto(tmp_path):
    env = build("env", "mock", max_steps=40, seed=1)
    buf = _collect(env, 10)
    ck = build("trainer", "bc_torch").fit(
        buf, {"epochs": 5, "device": "auto", "out_dir": str(tmp_path)})
    assert ck.meta["device"] in ("cpu", "cuda")
