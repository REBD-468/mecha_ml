"""Unity 验收：先在 Unity 里按 Play，再运行本脚本。

    python accept_unity.py                  # 目标看 unity.local.json，默认自带 demo
    python accept_unity.py --target local   # 本机游戏：检查 GameBridge 的接线是否完整

demo 实时速度下约 3 分钟；在 Unity 窗口按 T 加速后只需几秒。
不开 Unity 也能跑：先启动 `dotnet run --project unity_demo/headless -c Release`。
"""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
import traceback

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

from mecha_ml import builtin  # noqa: E402,F401
from mecha_ml.registry import build  # noqa: E402
from mecha_ml.unity_config import resolve_target  # noqa: E402

LIGHT, RIGHT = 0, 9


def keys(*pressed):
    return [int(i in pressed) for i in range(10)]


def check_handshake(env):
    names = set(env.observation_space.to_spec()["spaces"])
    assert names == {"dist", "hp_self", "hp_enemy", "gauge", "enemy_windup"}, names
    assert env.scene["scene_id"] == "unity_demo", env.scene
    return "观测 5 项、动作 10 键"


def check_move(env):
    start = env.reset()["dist"][0]
    for _ in range(3):
        obs, *_ = env.step(keys(RIGHT))
    assert obs["dist"][0] < start - 0.5, (start, obs)
    return f"距离 {start:.1f} → {obs['dist'][0]:.1f}"


def check_attack(env):
    obs = env.reset()
    for _ in range(300):
        obs, reward, done, info = env.step(keys(RIGHT if obs["dist"][0] > 1.7 else LIGHT))
        if info["damage_dealt"] > 0:
            assert obs["hp_enemy"][0] < 100
            return f"打中，敌方血量 {obs['hp_enemy'][0]:.0f}"
        if done:
            break
    raise AssertionError("一整回合都没打中")


def check_round_end(env):
    env.reset()
    for n in range(1, 400):
        *_, done, info = env.step(keys())
        if done:
            assert not info["win"]
            return f"站着不动，{n} 步后落败"
    raise AssertionError("回合没有结束")


def check_bc(env):
    buf = build("buffer", "memory")
    for ep in build("collector", "rollout").collect(
            env, lambda o: env.read_teleop(),
            {"episodes": 8, "max_steps": 400, "source": "teleop"}):
        buf.extend(ep)
    with tempfile.TemporaryDirectory() as d:
        ck = build("trainer", "bc_linear").fit(buf, {"epochs": 30, "lr": 0.1, "out_dir": d})
        pol = build("policy", "bc_linear")
        pol.load(ck.path)
    m = build("evaluator", "winrate").evaluate(pol, env, 5)
    assert ck.meta["final_acc"] > 0.9 and m["win_rate"] >= 0.6, (ck.meta, m)
    return f"模仿准确率 {ck.meta['final_acc']}，5 场胜率 {m['win_rate']:.2f}"


def check_local_observation(env):
    seen = [env.reset()]
    for i in range(300):
        obs, *_, done, _info = env.step(keys(RIGHT if i % 20 < 10 else LIGHT))
        seen.append(obs)
        if done:
            break
    names = list(seen[0])
    assert set(names) == set(env.observation_space.to_spec()["spaces"]), "观测字段与 obs_spec 不一致"
    moving = [k for k in names if any(o[k] != seen[0][k] for o in seen)]
    assert "dist" in moving, "发移动键后 dist 一直不变：检查 ObservationJson() 和 ApplyKeys()"
    return f"会变化的观测：{', '.join(moving)}"


def check_local_teleop(env):
    print("       （请在接下来几秒里随意操作机甲）", flush=True)
    env.reset()
    for _ in range(600):
        if any(env.read_teleop()):
            return "能读到玩家按键"
        if env.step(keys())[2]:
            env.reset()
    raise AssertionError("示范按键一直是全 0：检查 TeleopJson()")


def check_local_round_end(env):
    env.reset()
    for n in range(1, 20000):
        if env.step(keys())[2]:
            env.reset()
            assert not env.step(keys())[2], "reset 后回合仍是结束状态：检查 ResetRound()"
            return f"{n} 步后结束，且能重开"
    raise AssertionError("回合一直不结束：检查 ReadDone()。修好之前不要跑训练，评估会停不下来")


LOCAL_CHECKS = [
    ("观测随操作变化", check_local_observation),
    ("能读到示范按键", check_local_teleop),
    ("回合会结束并能重开（站着不动，等对方获胜或超时）", check_local_round_end),
]

DEMO_CHECKS = [
    ("握手", check_handshake),
    ("移动：发“右”，与敌人的距离变小", check_move),
    ("攻击：靠近后轻击，敌方掉血", check_attack),
    ("回合会正常结束", check_round_end),
    ("采集示范 → 训练 bc_linear → 上场对战", check_bc),
]


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--target", choices=("demo", "local"))
    p.add_argument("--host")
    p.add_argument("--port", type=int)
    args = p.parse_args()
    try:
        target, _ = resolve_target(args.target)
        env = build("env", "unity", target=target, host=args.host, port=args.port)
    except (ConnectionError, RuntimeError, ValueError) as e:
        print(e)
        return 2
    checks = DEMO_CHECKS if target == "demo" else LOCAL_CHECKS
    print(f"目标：{target}")
    passed = 0
    for name, fn in checks:
        try:
            detail, ok = fn(env), True
        except Exception as e:  # noqa: BLE001
            detail, ok = f"{type(e).__name__}: {e}", False
            if os.environ.get("ACCEPT_VERBOSE"):
                traceback.print_exc()
        print(f"[{'PASS' if ok else 'FAIL'}] {name}\n       {detail}", flush=True)
        passed += ok
    env.close()
    print(f"结果：{passed}/{len(checks)} 通过")
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
