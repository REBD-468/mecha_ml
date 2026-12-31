"""接管帧保存人类实际动作；评估器在回合不结束时不会卡死。"""

from __future__ import annotations

import pytest

from mecha_ml import builtin  # noqa: F401
from mecha_ml.envs.mock_env import MockFightEnv
from mecha_ml.registry import build
from mecha_ml.types import ControlMode, Source

POLICY = [0] * 10
HUMAN = [1] + [0] * 9


class TakeoverEnv(MockFightEnv):
    """每隔一步由人类接管，执行的是 HUMAN 而不是策略给的动作。"""

    report_action = True

    def step(self, action):
        takeover = self.t % 2 == 1
        obs, reward, done, info = super().step(HUMAN if takeover else action)
        info["intervened"] = takeover
        if takeover and self.report_action:
            info["executed_action"] = HUMAN
        return obs, reward, done, info


def _collect(env, actor):
    return build("collector", "rollout").collect(env, actor, {"episodes": 1, "max_steps": 6})[0]


def test_takeover_frames_store_human_action():
    frames = _collect(TakeoverEnv(seed=0), lambda o: POLICY).transitions
    assert [(t.source, t.action) for t in frames] == [
        (Source.MODEL, POLICY), (Source.HUMAN, HUMAN)] * 3


def test_takeover_without_action_is_an_error():
    env = TakeoverEnv(seed=0)
    env.report_action = False
    with pytest.raises(ValueError, match="executed_action"):
        _collect(env, lambda o: POLICY)


def test_mock_intervention_mode_still_collects():
    env = MockFightEnv(seed=0)
    env.set_control_mode(ControlMode.INTERVENTION)
    frames = _collect(env, lambda o: env.read_teleop()).transitions
    assert {t.source for t in frames} == {Source.HUMAN}


class EndlessEnv(MockFightEnv):
    def step(self, action):
        obs, reward, _done, info = super().step(action)
        return obs, reward, False, {**info, "win": True}


def test_evaluator_stops_endless_rounds():
    env = EndlessEnv(seed=0)
    policy = build("policy", "random", action_space=env.action_space)
    m = build("evaluator", "winrate", max_steps=50).evaluate(policy, env, 3)
    assert (m["timeout_rate"], m["win_rate"]) == (1.0, 0.0)


def test_evaluator_round_ending_on_last_step_is_not_timeout():
    env = MockFightEnv(max_steps=5, seed=0)
    policy = build("policy", "random", action_space=env.action_space)
    m = build("evaluator", "winrate", max_steps=5).evaluate(policy, env, 3)
    assert m["timeout_rate"] == 0.0
