"""参考实现：回合采集器（数据采集核）。

按 cfg 跑若干回合，用 actor 产生动作，逐帧打上 source 标记存进 Episode。
INTERVENTION 档下，若该步发生人类接管，则该帧 source 记为 HUMAN（供后训练筛选），
且 action 记为人类**实际执行**的动作（info["executed_action"]），而不是 actor 原本想做的动作。
"""

from __future__ import annotations

from ..contracts.collector import Actor, Collector
from ..contracts.env import FightEnv
from ..types import Episode, Source, Transition
from ..registry import register


@register("collector", "rollout")
class RolloutCollector(Collector):
    def collect(self, env: FightEnv, actor: Actor, cfg: dict) -> list[Episode]:
        episodes = int(cfg.get("episodes", 1))
        max_steps = int(cfg.get("max_steps", 1000))
        default_source = Source(cfg.get("source", "model"))

        out: list[Episode] = []
        for ep_i in range(episodes):
            obs = env.reset()
            ep = Episode(meta={"index": ep_i, "source": default_source.value})
            for _ in range(max_steps):
                action = actor(obs)
                next_obs, reward, done, info = env.step(action)
                src = default_source
                if info.get("intervened"):
                    src = Source.HUMAN
                    if "executed_action" not in info:
                        # 存 actor 的动作会让后训练学到「被纠正掉的错误」，宁可停下
                        raise ValueError(
                            "环境报告了人类接管(intervened)，但 info 里没有 executed_action，"
                            "无法得知人类实际执行的动作")
                    action = info["executed_action"]
                ep.transitions.append(
                    Transition(
                        obs=obs,
                        action=action,
                        reward=reward,
                        next_obs=next_obs,
                        done=done,
                        info=info,
                        source=src,
                    )
                )
                obs = next_obs
                if done:
                    break
            out.append(ep)
        return out
