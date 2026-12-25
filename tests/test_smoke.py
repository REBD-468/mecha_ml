"""M0 冒烟测试：整条内置流程在 MockFightEnv 上端到端跑通（零外部依赖）。"""

from __future__ import annotations

from mecha_ml import builtin  # noqa: F401  # 触发注册
from mecha_ml.registry import available, build
from mecha_ml.spaces import Dict, MultiBinary, Space
from mecha_ml.data import save_episode, load_episode
from mecha_ml.types import Episode, Source, Transition


def _pipeline_cfg():
    return {
        "collect": {
            "collector": "rollout",
            "actor": "teleop",
            "cfg": {"episodes": 8, "max_steps": 40, "source": "teleop"},
        },
        "buffer": {"name": "memory", "params": {}},
        "train": {"trainer": "bc_stub", "cfg": {"epochs": 2, "out_dir": "runs"}},
        "policy": {"name": "random", "params": {}},
        "eval": {"evaluator": "winrate", "n": 10},
    }


def test_end_to_end_runs():
    env = build("env", "mock", max_steps=40, seed=1)
    pipeline = build("pipeline", "llm_route")
    results = pipeline.run(env, _pipeline_cfg())

    assert results["data_frames"] > 0
    assert "metrics" in results
    m = results["metrics"]
    assert 0.0 <= m["win_rate"] <= 1.0
    assert m["episodes"] == 10.0
    # 三个阶段都执行了
    stages = [s["stage"] for s in results["stages"]]
    assert stages == ["collect", "pretrain", "evaluate"]


def test_registry_has_builtins():
    reg = available()
    assert "mock" in reg["env"]
    assert "llm_route" in reg["pipeline"]
    assert "rollout" in reg["collector"]
    assert "winrate" in reg["evaluator"]


def test_space_spec_roundtrip():
    sp = Dict({"keys": MultiBinary(10)})
    spec = sp.to_spec()
    back = Space.from_spec(spec)
    assert back.to_spec() == spec
    sample = back.sample()
    assert back.contains(sample)


def test_data_management_lineage(tmp_path):
    root = str(tmp_path / "managed")
    env = build("env", "mock", max_steps=30, seed=3)
    pipeline = build("pipeline", "llm_route")
    cfg = _pipeline_cfg()
    cfg["manage"] = {
        "store": "local", "root": root,
        "dataset_id": "ds_test", "artifact_id": "pol_test",
    }
    res = pipeline.run(env, cfg)
    assert "run_id" in res
    mgr = build("dataset_store", "local", root=root)
    assert len(mgr.list_datasets()) == 1
    assert len(mgr.list_artifacts()) == 1
    lin = mgr.lineage(res["run_id"])
    assert lin["dataset"] and lin["artifact"]
    assert lin["contract_version"] == "1.0"
    assert lin["plugins"]  # 记录了所用插件版本


def test_scene_and_reserved_roundtrip(tmp_path):
    from mecha_ml.types import SceneDescriptor, Transform
    ep = Episode(
        transitions=[
            Transition(
                obs={"d": [1.0]}, action=[0]*10, reward=0.0,
                next_obs={"d": [1.0]}, done=True, info={},
                timestamp=1.0, frame_index=3, agent_id="p2",
                label={"vote": 1}, sensor={"img": "shm://0"}, ext={"k": "v"},
            )
        ],
        scene=SceneDescriptor(
            scene_id="s1",
            frames={"cam": Transform((0, 1, -2), (0, 0, 0, 1), "world")},
        ),
    )
    p = tmp_path / "scene_ep.json"
    save_episode(str(p), ep)
    ep2 = load_episode(str(p))
    t = ep2.transitions[0]
    assert t.frame_index == 3 and t.sensor == {"img": "shm://0"} and t.ext == {"k": "v"}
    assert ep2.scene.frames["cam"].translation == (0.0, 1.0, -2.0)


def test_data_format_roundtrip(tmp_path):
    ep = Episode(
        transitions=[
            Transition(
                obs={"dist": [1.0]},
                action=[1, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                reward=1.0,
                next_obs={"dist": [2.0]},
                done=False,
                info={"win": False},
                source=Source.TELEOP,
            )
        ],
        meta={"index": 0},
    )
    p = tmp_path / "ep.json"
    save_episode(str(p), ep)
    ep2 = load_episode(str(p))
    assert len(ep2) == 1
    assert ep2.transitions[0].source == Source.TELEOP
