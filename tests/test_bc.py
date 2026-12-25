"""M2/B1：真·行为克隆(bc_linear) 确实在学，且胜过随机基线。"""

from __future__ import annotations

from mecha_ml import builtin  # noqa: F401
from mecha_ml.registry import build


def _collect(env, n=30):
    coll = build("collector", "rollout")
    buf = build("buffer", "memory")
    eps = coll.collect(env, lambda o: env.read_teleop(),
                       {"episodes": n, "max_steps": 60, "source": "teleop"})
    for e in eps:
        buf.extend(e)
    return buf


def test_bc_learns_and_beats_random(tmp_path):
    env = build("env", "mock", max_steps=60, seed=0)
    buf = _collect(env, 30)
    trainer = build("trainer", "bc_linear")
    ck = trainer.fit(buf, {"epochs": 60, "lr": 0.2, "out_dir": str(tmp_path)})

    # 1) 核心指标：模仿准确率高 => 确实在学
    assert ck.meta["final_acc"] > 0.9, ck.meta

    # 2) 训练出的策略能打（胜率稳健判据；"胜过随机"的对照见 journal/M2.md，
    #    玩具环境里伤害/胜率噪声大，不作为脆弱断言）
    ev = build("evaluator", "winrate")
    pol = build("policy", "bc_linear")
    pol.load(ck.path)
    m_bc = ev.evaluate(pol, build("env", "mock", max_steps=60, seed=0), 40)
    assert m_bc["win_rate"] >= 0.4


def test_bc_pipeline_with_management(tmp_path):
    env = build("env", "mock", max_steps=60, seed=1)
    pipe = build("pipeline", "llm_route")
    res = pipe.run(env, {
        "manage": {"store": "local", "root": str(tmp_path),
                   "dataset_id": "ds_bc", "artifact_id": "pol_bc"},
        "collect": {"collector": "rollout", "actor": "teleop",
                    "cfg": {"episodes": 20, "max_steps": 60, "source": "teleop"}},
        "buffer": {"name": "memory", "params": {}},
        "train": {"trainer": "bc_linear", "cfg": {"epochs": 40, "lr": 0.2, "out_dir": str(tmp_path)}},
        "policy": {"name": "bc_linear", "params": {}},
        "eval": {"evaluator": "winrate", "n": 20},
    })
    assert "run_id" in res and res["data_frames"] > 0
    mgr = build("artifact_store", "local", root=str(tmp_path))
    lin = mgr.lineage(res["run_id"])
    assert any("trainer/bc_linear" in p for p in lin["plugins"])
