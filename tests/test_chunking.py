"""动作分块的数据准备（纯 Python，任何环境都跑）。"""

from __future__ import annotations

import pytest

from mecha_ml import builtin  # noqa: F401
from mecha_ml.ml.chunking import chunk_actions, split_episodes
from mecha_ml.registry import build


def _episodes(max_steps):
    env = build("env", "mock", max_steps=60, seed=0)
    return build("collector", "rollout").collect(
        env, lambda o: env.read_teleop(),
        {"episodes": 5, "max_steps": max_steps, "source": "teleop"})


@pytest.mark.parametrize("max_steps", [60, 7])  # 7：被截断，回合末尾没有 done
def test_split_recovers_episode_boundaries(max_steps):
    eps = _episodes(max_steps)
    if max_steps == 7:
        assert not any(t.done for e in eps for t in e.transitions)
    flat = [t for e in eps for t in e.transitions]
    assert [len(e) for e in split_episodes(flat)] == [len(e) for e in eps]


def test_split_empty():
    assert split_episodes([]) == []


def test_chunk_actions_pads_tail():
    chunks, pads = chunk_actions([[1], [2], [3]], 2)
    assert chunks == [[[1], [2]], [[2], [3]], [[3], [3]]]
    assert pads == [[False, False], [False, False], [False, True]]


def test_chunk_size_must_be_positive():
    with pytest.raises(ValueError):
        chunk_actions([[1]], 0)
