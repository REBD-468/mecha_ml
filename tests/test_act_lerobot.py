"""B2+：LeRobot ACT(act_lerobot) 确实在学、能走完整流程、有状态推理正确。

无 torch / lerobot 时自动跳过。
"""

from __future__ import annotations

import pytest

pytest.importorskip("torch")
pytest.importorskip("lerobot")

from mecha_ml import builtin  # noqa: E402,F401
from mecha_ml.registry import build  # noqa: E402

CHUNK = 4


def _buffer(seed, n):
    env = build("env", "mock", max_steps=60, seed=seed)
    buf = build("buffer", "memory")
    for e in build("collector", "rollout").collect(
            env, lambda o: env.read_teleop(),
            {"episodes": n, "max_steps": 60, "source": "teleop"}):
        buf.extend(e)
    return buf


@pytest.fixture(scope="module")
def ckpt(tmp_path_factory):
    return build("trainer", "act_lerobot").fit(_buffer(0, 30), {
        "epochs": 30, "chunk_size": CHUNK, "device": "cpu",
        "out_dir": str(tmp_path_factory.mktemp("act"))})


def _policy(ckpt, **kw):
    pol = build("policy", "act_lerobot", device="cpu", **kw)
    pol.load(ckpt.path)
    return pol


def test_act_learns_on_heldout(ckpt):
    assert ckpt.meta["num_episodes"] == 30
    assert ckpt.meta["final_acc"] > 0.9, ckpt.meta
    pol = _policy(ckpt)
    hits = []
    for t in _buffer(999, 10).all():      # 训练没见过的回合
        hits += [a == b for a, b in zip(pol.act(t.obs), t.action)]
    assert sum(hits) / len(hits) > 0.9


NEAR = {"dist": [1.0], "hp_self": [80.0], "hp_enemy": [80.0], "gauge": [10.0]}
FAR = {"dist": [9.0], "hp_self": [80.0], "hp_enemy": [80.0], "gauge": [10.0]}


def test_reacts_to_distance(ckpt):
    pol = _policy(ckpt)
    assert sum(pol.act(NEAR)[:6]) >= 4    # 近身：攻击
    far = pol.act(FAR)
    assert sum(far[:6]) == 0 and far[9] == 1   # 远：靠近


def test_reset_clears_action_queue(ckpt):
    pol = _policy(ckpt, n_action_steps=CHUNK)
    fresh_far = _policy(ckpt).act(FAR)
    pol.act(NEAR)                         # 队列里还剩 CHUNK-1 个「近身」动作
    pol.reset()
    assert pol.act(FAR) == fresh_far


def test_temporal_ensemble_runs(ckpt):
    pol = _policy(ckpt, temporal_ensemble_coeff=0.01)
    m = build("evaluator", "winrate").evaluate(
        pol, build("env", "mock", max_steps=60, seed=0), 3)
    assert m["episodes"] == 3


def test_rejects_non_binary_actions(tmp_path):
    buf = _buffer(0, 1)
    buf.all()[0].action[0] = 0.7
    with pytest.raises(ValueError, match="0/1"):
        build("trainer", "act_lerobot").fit(buf, {"out_dir": str(tmp_path)})


def test_rejects_foreign_checkpoint(tmp_path):
    ck = build("trainer", "bc_torch").fit(
        _buffer(0, 2), {"epochs": 1, "device": "cpu", "out_dir": str(tmp_path)})
    with pytest.raises(ValueError, match="act_lerobot"):
        build("policy", "act_lerobot", device="cpu").load(ck.path)
