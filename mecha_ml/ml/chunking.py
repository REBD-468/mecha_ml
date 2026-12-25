"""动作分块（action chunking）的数据准备（纯 Python，零依赖）。

序列策略（ACT / VLA）要学「看到当前观测 → 预测未来 K 步动作」，因此训练目标是
一段动作而不是一个动作。`Buffer.all()` 给的是打平的帧，这里负责：

1. 找回回合边界 —— 动作块**绝不能跨回合**，否则会学到「上一局结尾接下一局开头」。
2. 回合末尾不足 K 步时补齐，并给出 `is_pad` 标记，让损失函数忽略补出来的部分。
"""

from __future__ import annotations

from ..types import Transition


def split_episodes(transitions: list[Transition]) -> list[list[Transition]]:
    """把打平的帧切回一个个回合。

    两种边界：`done=True`；或本帧的 next_obs 接不上下一帧的 obs
    （采集被 max_steps 截断、或缓冲中途缺帧时没有 done，只能靠这个判断）。
    """
    episodes: list[list[Transition]] = []
    cur: list[Transition] = []
    for t in transitions:
        if cur and (cur[-1].done or cur[-1].next_obs != t.obs):
            episodes.append(cur)
            cur = []
        cur.append(t)
    if cur:
        episodes.append(cur)
    return episodes


def chunk_actions(
    actions: list[list[int]], chunk_size: int
) -> tuple[list[list[list[int]]], list[list[bool]]]:
    """单个回合的动作序列 → 每帧一个长度 K 的动作块 + 补齐标记。

    补齐部分重复最后一个动作（数值上无意义，由 is_pad 屏蔽）。
    """
    if chunk_size < 1:
        raise ValueError(f"chunk_size 必须 >= 1，收到 {chunk_size}")
    n = len(actions)
    chunks, pads = [], []
    for i in range(n):
        chunks.append([actions[min(i + k, n - 1)] for k in range(chunk_size)])
        pads.append([i + k >= n for k in range(chunk_size)])
    return chunks, pads
