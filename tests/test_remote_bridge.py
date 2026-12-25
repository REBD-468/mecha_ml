"""M1：RemoteFightEnv ↔ fake_game 桥接（不开 Unity）端到端测试。"""

from __future__ import annotations

import threading

from mecha_ml import builtin  # noqa: F401
from mecha_ml.registry import build
from mecha_ml.tools.fake_game import FakeGame


def _serve():
    g = FakeGame(port=0, seed=5)
    th = threading.Thread(target=g.serve_forever, daemon=True)
    th.start()
    return g


def test_handshake_and_rollout():
    g = _serve()
    try:
        env = build("env", "remote", game_port=g.port, timeout=3.0)
        assert env.action_space.to_spec() == {"type": "multibinary", "n": 10}
        assert env.scene["scene_id"] == "arena_01"
        obs = env.reset()
        assert env.observation_space.contains(obs)
        done, steps = False, 0
        while not done and steps < 100:
            obs, r, done, info = env.step(env.action_space.sample())
            steps += 1
        assert steps > 0 and "win" in info
        env.close()
    finally:
        g.stop()


def test_pipeline_over_remote():
    g = _serve()
    try:
        env = build("env", "remote", game_port=g.port, timeout=3.0)
        pipe = build("pipeline", "llm_route")
        res = pipe.run(env, {
            "collect": {"collector": "rollout", "actor": "teleop",
                        "cfg": {"episodes": 2, "max_steps": 50, "source": "teleop"}},
            "buffer": {"name": "memory", "params": {}},
            "train": {"trainer": "bc_stub", "cfg": {"epochs": 1, "out_dir": "runs"}},
            "policy": {"name": "random", "params": {}},
            "eval": {"evaluator": "winrate", "n": 2},
        })
        env.close()
        assert res["data_frames"] > 0 and "metrics" in res
    finally:
        g.stop()
