"""内置「LLM 路线」流程（流程核的默认实现）。

串起阶段：采集 → 数据集 → 预训练 → 推理/评估。全部组件按名从注册表解析，
因此每个阶段都能被 B 级二次开发替换（Python 或 C++），而本编排不变。

cfg（pipeline.params）结构示例见 configs/builtin_smoke.json。
"""

from __future__ import annotations

from ..contracts.env import FightEnv
from ..contracts.pipeline import Pipeline
from ..registry import build, register
from ..version import CONTRACT_VERSION


def _make_actor(env: FightEnv, name: str):
    """把 actor 名解析成「观测→动作」的可调用。"""
    if name == "teleop":
        return lambda _obs: env.read_teleop()
    if name == "random":
        pol = build("policy", "random", action_space=env.action_space)
        return lambda obs: pol.act(obs)
    raise ValueError(f"未知 actor: {name!r}（可选 teleop/random）")


@register("pipeline", "llm_route")
class LLMRoutePipeline(Pipeline):
    def run(self, env: FightEnv, cfg: dict) -> dict:
        results: dict = {"stages": []}

        # 0) 数据管理（可选）：配置里给了 manage 才启用。
        #    store 参数通用透传：local 用 root=...；http 用 base_url=... / host/port。
        manager = None
        mcfg = cfg.get("manage")
        if mcfg:
            _reserved = {"store", "dataset_id", "artifact_id", "parent_run", "record_run"}
            store_params = {k: v for k, v in mcfg.items() if k not in _reserved}
            manager = build("dataset_store", mcfg.get("store", "local"), **store_params)

        # 1) 数据集（数据核）
        buf_cfg = cfg.get("buffer", {"name": "memory", "params": {}})
        buffer = build("buffer", buf_cfg["name"], **buf_cfg.get("params", {}))

        # 2) 采集（采集核）
        c = cfg["collect"]
        collector = build("collector", c.get("collector", "rollout"))
        actor = _make_actor(env, c.get("actor", "teleop"))
        episodes = collector.collect(env, actor, c.get("cfg", {}))
        for ep in episodes:
            buffer.extend(ep)
        results["stages"].append(
            {"stage": "collect", "episodes": len(episodes), "frames": len(buffer)}
        )

        # 2.5) 轨迹纳入数据管理（可选）
        dataset_ref = None
        if manager:
            for ep in episodes:
                manager.put_episode(mcfg["dataset_id"], ep)
            dataset_ref = manager.commit(mcfg["dataset_id"])
            results["stages"].append(
                {"stage": "dataset_commit",
                 "dataset": dataset_ref.dataset_id + "@" + dataset_ref.version.version,
                 "frames": dataset_ref.num_frames}
            )

        # 3) 预训练（预训练核）
        t = cfg["train"]
        trainer = build("trainer", t.get("trainer", "bc_stub"))
        checkpoint = trainer.fit(buffer, t.get("cfg", {}))
        results["stages"].append(
            {"stage": "pretrain", "checkpoint": checkpoint.path}
        )

        # 4) 推理策略（推理核）—— 加载 checkpoint
        p = cfg.get("policy", {"name": "random", "params": {}})
        policy = build(
            "policy", p["name"], action_space=env.action_space, **p.get("params", {})
        )
        policy.load(checkpoint.path)

        # 5) 评估（评估核）
        e = cfg["eval"]
        evaluator = build("evaluator", e.get("evaluator", "winrate"), **e.get("params", {}))
        metrics = evaluator.evaluate(policy, env, int(e.get("n", 10)))
        results["stages"].append({"stage": "evaluate", "metrics": metrics})

        # 6) 产物 + 运行记录纳入数据管理（可选，带血缘与插件/契约版本）
        if manager:
            from ..manage.schema import RunRecord, capture_plugins, new_run_id
            import datetime as _dt

            run_id = new_run_id()
            ds_tag = dataset_ref.dataset_id + "@" + dataset_ref.version.version if dataset_ref else ""
            art_ref = manager.put(
                mcfg.get("artifact_id", "policy"), checkpoint.path, kind="checkpoint",
                meta={"trainer": t.get("trainer", "bc_stub"),
                      "produced_by_run": run_id, "trained_on_dataset": ds_tag},
            )
            selections = [
                ("collector", c.get("collector", "rollout")),
                ("buffer", buf_cfg["name"]),
                ("trainer", t.get("trainer", "bc_stub")),
                ("policy", p["name"]),
                ("evaluator", e.get("evaluator", "winrate")),
                ("pipeline", "llm_route"),
            ]
            run = RunRecord(
                run_id=run_id,
                created_at=_dt.datetime.now(_dt.timezone.utc).isoformat(),
                contract_version=CONTRACT_VERSION,
                pipeline="llm_route",
                config=cfg,
                metrics=metrics,
                dataset=dataset_ref,
                artifact=art_ref,
                plugins=capture_plugins(selections),
                parent_run=mcfg.get("parent_run", ""),
            )
            manager.record(run)
            results["run_id"] = run_id
            results["stages"].append(
                {"stage": "run_record", "run_id": run_id,
                 "artifact": art_ref.artifact_id + "@" + art_ref.version.version}
            )

        results["data_frames"] = len(buffer)
        results["checkpoint"] = checkpoint.path
        results["metrics"] = metrics
        return results
