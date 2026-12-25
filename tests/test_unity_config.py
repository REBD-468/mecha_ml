"""Unity 目标切换（demo / local）：配置读取、身份核对、编辑器查找。"""

from __future__ import annotations

import json
import threading

import pytest

from mecha_ml import builtin  # noqa: F401
from mecha_ml import unity_config
from mecha_ml.registry import build
from mecha_ml.tools.fake_game import FakeGame, default_scene
from mecha_ml.tools.unity_open import find_editor


@pytest.fixture
def local_config(tmp_path, monkeypatch):
    path = tmp_path / "unity.local.json"
    monkeypatch.setattr(unity_config, "CONFIG_PATH", str(path))
    return lambda data: path.write_text(
        data if isinstance(data, str) else json.dumps(data), encoding="utf-8-sig")


@pytest.fixture
def game():
    """scene_id=arena_01，与 GameBridge.cs 相同，充当「本机游戏」。"""
    servers = []

    def start(scene_id="arena_01"):
        g = FakeGame(port=0, scene={**default_scene(), "scene_id": scene_id})
        threading.Thread(target=g.serve_forever, daemon=True).start()
        servers.append(g)
        return g.port
    yield start
    for g in servers:
        g.stop()


def test_defaults_to_demo(local_config):
    assert unity_config.resolve_target()[0] == "demo"


def test_file_selects_target_and_argument_overrides(local_config):
    local_config({"target": "local", "local": {"port": 50200}})
    name, t = unity_config.resolve_target()
    assert (name, t["port"], t["host"]) == ("local", 50200, "127.0.0.1")
    assert unity_config.resolve_target("demo")[0] == "demo"


@pytest.mark.parametrize("bad", [
    {"target": "dmeo"}, {"prot": 1}, {"local": {"prot": 1}}, '{"local": {"project": "D:\\games"}}'])
def test_mistakes_are_reported(local_config, bad):
    local_config(bad)
    with pytest.raises(ValueError):
        unity_config.resolve_target()


def test_connects_to_selected_target(local_config, game):
    local_config({"target": "local", "local": {"port": game()}})
    env = build("env", "unity")
    assert env.reset()
    env.close()


@pytest.mark.parametrize("target,scene", [("demo", "arena_01"), ("local", "unity_demo")])
def test_refuses_wrong_game(local_config, game, target, scene):
    local_config({"target": target, target: {"port": game(scene)}})
    with pytest.raises(RuntimeError, match="scene_id"):
        build("env", "unity")


def test_run_config_separates_datasets(local_config):
    cfg = {"env": {"name": "unity"}, "pipeline": {"dataset_id": "unity_{unity_target}"}}
    out = unity_config.apply_target(cfg, "local")
    assert out["pipeline"]["dataset_id"] == "unity_local"
    assert out["env"]["params"]["target"] == "local"
    with pytest.raises(ValueError):
        unity_config.apply_target({"env": {"name": "mock"}}, "local")


def test_find_editor_requires_matching_version(tmp_path):
    exe = tmp_path / "2022.3.62f1" / "Editor" / "Unity.exe"
    exe.parent.mkdir(parents=True)
    exe.touch()
    patterns = [str(tmp_path / "*" / "Editor" / "Unity.exe")]
    assert find_editor("2022.3.62f1", "", patterns) == str(exe)
    assert find_editor("6000.0.1f1", str(exe), patterns) == str(exe)
    with pytest.raises(ValueError, match="6000.0.1f1"):
        find_editor("6000.0.1f1", "", patterns)
