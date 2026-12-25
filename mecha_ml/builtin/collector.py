"""参考实现：回合采集器（数据采集核）。

按 cfg 跑若干回合，用 actor 产生动作，逐帧打上 source 标记存进 Episode。
INTERVENTION 档下，若该步发生人类接管，则该帧 source 记为 HUMAN（供后训练筛选）。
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
                src = (
                    Source.HUMAN
                    if info.get("intervened")
                    else default_source
                )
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
