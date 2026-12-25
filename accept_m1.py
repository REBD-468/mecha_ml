"""M1 验收（B 类：不开 Unity）—— 桥接协议 + RemoteFightEnv + fake_game 端到端。

    cd d:/projects/VRAST/mecha_ml
    python accept_m1.py

全自动项通过退出码 0。真 Unity 的视觉验收项见 csharp_bridge/README.md（需人工）。
"""

from __future__ import annotations

import os
import sys
import threading
import traceback

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

from mecha_ml import builtin  # noqa: E402,F401  触发注册
from mecha_ml.registry import build  # noqa: E402
from mecha_ml.tools.fake_game import FakeGame  # noqa: E402

_results: list[tuple[str, bool, str]] = []


def check(name: str):
    def deco(fn):
        try:
            _results.append((name, True, str(fn() or "")))
        except Exception as e:  # noqa: BLE001
            _results.append((name, False, f"{type(e).__name__}: {e}"))
            if os.environ.get("ACCEPT_VERBOSE"):
                traceback.print_exc()
        return fn
    return deco


def _with_fake_game(fn, seed=0):
    g = FakeGame(port=0, seed=seed)
    th = threading.Thread(target=g.serve_forever, daemon=True)
    th.start()
    try:
        return fn(g)
    finally:
        g.stop()


@check("握手：RemoteFightEnv 从 fake_game 协商到 obs/act 空间与 scene")
def _():
    def body(g):
        env = build("env", "remote", game_port=g.port, timeout=3.0)
        assert env.action_space.to_spec()["type"] == "multibinary"
        assert "dist" in env.observation_space.to_spec()["spaces"]
        assert env.scene and env.scene["scene_id"] == "arena_01"
        env.close()
        return "obs_spec/act_spec/scene 协商成功"
    return _with_fake_game(body)


@check("往返：reset/step 经 UDP 收发，观测与 info 正常")
def _():
    def body(g):
        env = build("env", "remote", game_port=g.port, timeout=3.0)
        obs = env.reset()
        assert env.observation_space.contains(obs), obs
        done = False
        steps = 0
        while not done and steps < 100:
            obs, r, done, info = env.step(env.action_space.sample())
            steps += 1
        assert steps > 0 and "win" in info
        env.close()
        return f"跑完 1 回合，{steps} 步，info 含胜负字段"
    return _with_fake_game(body)


@check("遥操作：read_teleop 返回游戏侧主臂动作（采集用）")
def _():
    def body(g):
        env = build("env", "remote", game_port=g.port, timeout=3.0)
        env.reset()
        a = env.read_teleop()
        assert isinstance(a, list) and len(a) == 10
        env.close()
        return f"teleop={a}"
    return _with_fake_game(body)


@check("端到端：内置 llm_route 流程在 remote 环境上跑通（不开 Unity）")
def _():
    def body(g):
        env = build("env", "remote", game_port=g.port, timeout=3.0)
        pipe = build("pipeline", "llm_route")
        res = pipe.run(env, {
            "collect": {"collector": "rollout", "actor": "teleop",
                        "cfg": {"episodes": 3, "max_steps": 60, "source": "teleop"}},
            "buffer": {"name": "memory", "params": {}},
            "train": {"trainer": "bc_stub", "cfg": {"epochs": 1, "out_dir": "runs"}},
            "policy": {"name": "random", "params": {}},
            "eval": {"evaluator": "winrate", "n": 3},
        })
        env.close()
        assert res["data_frames"] > 0 and "metrics" in res
        return f"采集{res['data_frames']}帧→训练→评估 win_rate={res['metrics']['win_rate']}"
    return _with_fake_game(body)


@check("C# 桥接源码就位（贴进 Unity 用）")
def _():
    for f in ("csharp_bridge/GameBridge.cs", "csharp_bridge/README.md"):
        assert os.path.isfile(os.path.join(ROOT, f)), f
    return "GameBridge.cs + README 就位"


def main() -> int:
    print("=" * 64)
    print(" M1 验收（B 类·不开 Unity）  —  Python", ".".join(map(str, sys.version_info[:3])))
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
    print("人工/视觉验收（需真 Unity）见 csharp_bridge/README.md。")
    return 0 if passed == len(_results) else 1


if __name__ == "__main__":
    sys.exit(main())
