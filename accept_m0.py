"""M0 验收脚本 —— 零依赖，逐项 PASS/FAIL，一条命令出结论。

    cd d:/projects/VRAST/mecha_ml
    python accept_m0.py

全部自动项通过则退出码 0；任一失败则非 0。文档型交付物（协议/契约说明）
在末尾以「人工复核」列出，脚本只校验其存在。
"""

from __future__ import annotations

import os
import sys
import traceback

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

_results: list[tuple[str, bool, str]] = []


def check(name: str):
    def deco(fn):
        try:
            detail = fn() or ""
            _results.append((name, True, str(detail)))
        except Exception as e:  # noqa: BLE001
            _results.append((name, False, f"{type(e).__name__}: {e}"))
            if os.environ.get("ACCEPT_VERBOSE"):
                traceback.print_exc()
        return fn

    return deco


# --- 交付物 8：契约版本冻结 ---
@check("契约版本冻结 CONTRACT_VERSION=1.0")
def _():
    from mecha_ml.version import CONTRACT_VERSION
    assert CONTRACT_VERSION == "1.0", CONTRACT_VERSION
    return f"CONTRACT_VERSION={CONTRACT_VERSION}"


# --- 交付物 1：三层契约可导入 ---
@check("三层契约齐全(env/policy/trainer/buffer/reward/collector/evaluator/pipeline)")
def _():
    from mecha_ml.contracts import (
        FightEnv, Policy, Trainer, Buffer, RewardFn, Collector, Evaluator, Pipeline,
    )
    for c in (FightEnv, Policy, Trainer, Buffer, RewardFn, Collector, Evaluator, Pipeline):
        assert hasattr(c, "__abstractmethods__"), c
    return "8 个契约均为抽象基类"


# --- 交付物 2a：Space 规格语言中立往返 ---
@check("Space 规格 to_spec/from_spec 往返一致")
def _():
    from mecha_ml.spaces import Box, Dict, Discrete, MultiBinary, Space
    for sp in (Discrete(5), MultiBinary(10), Box(0.0, 1.0, 3),
               Dict({"d": Box(0, 10, 1), "k": MultiBinary(10)})):
        back = Space.from_spec(sp.to_spec())
        assert back.to_spec() == sp.to_spec(), sp
        assert back.contains(back.sample())
    return "discrete/multibinary/box/dict 全往返一致"


# --- 交付物 2b：注册表含 kind，内置项齐全 ---
@check("注册表含 kind 且内置插件齐全")
def _():
    from mecha_ml import builtin  # noqa: F401
    from mecha_ml.registry import available
    reg = available()
    need = {
        "env": "mock", "policy": "random", "trainer": "bc_stub",
        "buffer": "memory", "collector": "rollout", "evaluator": "winrate",
        "pipeline": "llm_route",
    }
    for cat, name in need.items():
        assert name in reg[cat], f"缺 {cat}/{name}"
        assert reg[cat][name] in ("python", "pybind11", "native"), reg[cat][name]
    return f"{sum(len(v) for v in reg.values())} 个内置项，均带 kind"


# --- 交付物 3：数据格式 v1 往返(含 source 与版本) ---
@check("数据格式 v1 往返(含 source 标记与版本校验)")
def _():
    import tempfile
    from mecha_ml.data import DATA_FORMAT_VERSION, load_episode, save_episode
    from mecha_ml.types import Episode, Source, Transition
    assert DATA_FORMAT_VERSION == "1.0"
    ep = Episode(transitions=[Transition(
        obs={"dist": [1.0]}, action=[1] + [0]*9, reward=1.0,
        next_obs={"dist": [2.0]}, done=False, info={"win": False},
        source=Source.HUMAN)])
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "ep.json")
        save_episode(p, ep)
        ep2 = load_episode(p)
    assert ep2.transitions[0].source == Source.HUMAN
    return "回合存取往返、source=human 保留、版本号校验生效"


# --- 需求 2/3：备用字段 + 全局场景/坐标描述往返 ---
@check("帧级 5 备用字段 + 回合级 scene 坐标描述往返一致")
def _():
    import tempfile
    from mecha_ml.data import load_episode, save_episode
    from mecha_ml.types import (
        Episode, SceneDescriptor, Source, Transform, Transition,
    )
    scene = SceneDescriptor(
        scene_id="arena_01", convention="unity_lh_yup", unit_scale=1.0,
        frames={
            "arm_base": Transform((0.3, 0.0, 0.2), (0, 0, 0, 1), "world"),
            "camera": Transform((0.0, 1.2, -2.0), (0, 0, 0, 1), "world"),
        },
        arena_bounds={"min": [-5, 0, -5], "max": [5, 3, 5]},
    )
    t = Transition(
        obs={"dist": [1.0]}, action=[1] + [0]*9, reward=1.0,
        next_obs={"dist": [2.0]}, done=False, info={}, source=Source.HUMAN,
        timestamp=123.5, frame_index=7, agent_id="p1",
        label={"preference": 1}, sensor={"image": "shm://cam0"},
        ext={"custom": 42},
    )
    ep = Episode(transitions=[t], scene=scene, ext={"note": "x"})
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "ep.json")
        save_episode(p, ep)
        ep2 = load_episode(p)
    t2 = ep2.transitions[0]
    assert (t2.timestamp, t2.frame_index, t2.agent_id) == (123.5, 7, "p1")
    assert t2.label == {"preference": 1} and t2.sensor == {"image": "shm://cam0"}
    assert t2.ext == {"custom": 42}
    assert ep2.scene.scene_id == "arena_01"
    assert ep2.scene.frames["arm_base"].translation == (0.3, 0.0, 0.2)
    assert ep2.ext == {"note": "x"}
    return "5 备用字段 + scene(含命名坐标系) + ext 全部往返一致"


# --- 交付物 5：MockEnv 空流程端到端跑通 ---
@check("内置 LLM 路线流程在 MockEnv 上端到端跑通")
def _():
    from mecha_ml import builtin  # noqa: F401
    from mecha_ml.registry import build
    env = build("env", "mock", max_steps=40, seed=1)
    pipe = build("pipeline", "llm_route")
    res = pipe.run(env, {
        "collect": {"collector": "rollout", "actor": "teleop",
                    "cfg": {"episodes": 8, "max_steps": 40, "source": "teleop"}},
        "buffer": {"name": "memory", "params": {}},
        "train": {"trainer": "bc_stub", "cfg": {"epochs": 2, "out_dir": "runs"}},
        "policy": {"name": "random", "params": {}},
        "eval": {"evaluator": "winrate", "n": 10},
    })
    stages = [s["stage"] for s in res["stages"]]
    assert stages == ["collect", "pretrain", "evaluate"], stages
    assert res["data_frames"] > 0
    assert 0.0 <= res["metrics"]["win_rate"] <= 1.0
    return f"采集{res['data_frames']}帧→预训练→评估 win_rate={res['metrics']['win_rate']}"


# --- 交付物 7a：Python 阶段插件(B 级)可注册并运行 ---
@check("Python 阶段插件模板可注册并运行(B 级二次开发)")
def _():
    sys.path.insert(0, os.path.join(ROOT, "plugins", "python_stage_template"))
    import my_policy  # noqa: F401
    from mecha_ml.registry import available, build
    from mecha_ml.spaces import MultiBinary
    assert "my_rule_policy" in available("policy")
    p = build("policy", "my_rule_policy", action_space=MultiBinary(10), attack_dist=3.5)
    near = p.act({"dist": [2.0]})
    far = p.act({"dist": [8.0]})
    assert near[0] == 1 and far[9] == 1, (near, far)
    return "外部插件注册成功，近距出拳/远距靠近正确"


# --- 需求 B：数据管理（轨迹/产物/插件版本 + 血缘）端到端 ---
@check("数据管理：数据集/产物/运行记录 + 插件版本 + 血缘可用")
def _():
    import tempfile
    from mecha_ml import builtin  # noqa: F401
    from mecha_ml.registry import build
    with tempfile.TemporaryDirectory() as root:
        env = build("env", "mock", max_steps=40, seed=2)
        pipe = build("pipeline", "llm_route")
        res = pipe.run(env, {
            "manage": {"store": "local", "root": root,
                       "dataset_id": "ds1", "artifact_id": "pol1"},
            "collect": {"collector": "rollout", "actor": "teleop",
                        "cfg": {"episodes": 5, "max_steps": 40, "source": "teleop"}},
            "buffer": {"name": "memory", "params": {}},
            "train": {"trainer": "bc_stub", "cfg": {"epochs": 1, "out_dir": root}},
            "policy": {"name": "random", "params": {}},
            "eval": {"evaluator": "winrate", "n": 5},
        })
        run_id = res["run_id"]
        mgr = build("dataset_store", "local", root=root)
        assert len(mgr.list_datasets()) == 1
        assert len(mgr.list_artifacts()) == 1
        lin = mgr.lineage(run_id)
        assert lin["dataset"] and lin["artifact"]
        assert lin["contract_version"] == "1.0"
        assert any("trainer/bc_stub" in p for p in lin["plugins"])
    return f"run={run_id[:10]}… 数据集/产物/插件版本/契约版本/血缘齐全"


# --- 交付物 6：C++ 中立绑定头文件存在(规格镜像) ---
@check("C++ 中立绑定头文件存在(spaces/contracts/wire_protocol)")
def _():
    base = os.path.join(ROOT, "native", "include", "mecha_ml")
    for h in ("spaces.h", "contracts.h", "wire_protocol.h"):
        assert os.path.isfile(os.path.join(base, h)), h
    return "三个头文件就位"


# --- 交付物 7b：C++ 插件模板构建骨架存在 ---
@check("C++ 插件模板构建骨架存在(CMake/pyproject/src/shim)")
def _():
    base = os.path.join(ROOT, "plugins", "cpp_stage_template")
    for f in ("CMakeLists.txt", "pyproject.toml",
              os.path.join("src", "my_policy.cpp"),
              os.path.join("cpp_stage_plugin", "__init__.py")):
        assert os.path.isfile(os.path.join(base, f)), f
    return "模板四件套就位(编译需本地 cmake+编译器，属选修)"


# --- 交付物 4：文档型交付物存在(人工复核内容) ---
@check("文档交付物存在(桥接协议/契约说明/数据格式)")
def _():
    docs = os.path.join(ROOT, "docs")
    for f in ("CSHARP_BRIDGE_PROTOCOL.md", "CONTRACTS.md", "DATA_FORMAT_v1.md"):
        assert os.path.isfile(os.path.join(docs, f)), f
    return "3 份文档就位(内容请人工复核)"


def main() -> int:
    print("=" * 64)
    print(" M0 验收  —  Python", ".".join(map(str, sys.version_info[:3])))
    assert sys.version_info >= (3, 10), "需要 Python 3.10+"
    print("=" * 64)
    passed = 0
    for name, ok, detail in _results:
        mark = "PASS" if ok else "FAIL"
        print(f"[{mark}] {name}")
        if detail:
            print(f"       {detail}")
        passed += ok
    print("-" * 64)
    total = len(_results)
    print(f" 结果：{passed}/{total} 通过")
    print("=" * 64)
    print("人工复核项：docs/ 下 3 份文档内容；C++ 模板如需编译需本地 cmake+编译器(选修)。")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
