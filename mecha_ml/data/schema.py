"""数据格式 v1 —— 单一真源的序列化。

设计要点：
- **带版本号**：`format_version`，破坏性变更须升级并提供迁移。
- **每帧带 source**：model/human/teleop/script —— 后训练（DAgger）据此筛「人类纠正帧」。
- **每帧 5 个备用字段 + ext**：前向兼容，首次启用不升版（空值则序列化时省略）。
- **回合级 scene**：全局场景/坐标变换描述（游戏系↔机械臂系↔相机系对齐）。
- **LeRobot 兼容思路**：字段名与 LeRobot 的 `observation.*` / `action` 约定对齐，
  便于 M2 直接导出为 LeRobot dataset。此处给出语言中立的 JSON 表示。

M0 用 JSON；大规模时 M2 切换到 parquet/视频分离（LeRobot 原生格式），schema 语义不变。
"""

from __future__ import annotations

import json

from ..types import Episode, SceneDescriptor, Source, Transform, Transition

DATA_FORMAT_VERSION = "1.0"

# 帧级备用字段名（第 2 条）
_RESERVED_FIELDS = ("timestamp", "frame_index", "agent_id", "label", "sensor")


def _transform_to_dict(t: Transform) -> dict:
    return {
        "translation": list(t.translation),
        "rotation_quat": list(t.rotation_quat),
        "parent": t.parent,
    }


def _transform_from_dict(d: dict) -> Transform:
    return Transform(
        translation=tuple(d.get("translation", (0.0, 0.0, 0.0))),
        rotation_quat=tuple(d.get("rotation_quat", (0.0, 0.0, 0.0, 1.0))),
        parent=d.get("parent", "world"),
    )


def _scene_to_dict(s: SceneDescriptor) -> dict:
    return {
        "scene_id": s.scene_id,
        "convention": s.convention,
        "unit_scale": s.unit_scale,
        "frames": {name: _transform_to_dict(tr) for name, tr in s.frames.items()},
        "arena_bounds": s.arena_bounds,
        "ext": s.ext,
    }


def _scene_from_dict(d: dict) -> SceneDescriptor:
    return SceneDescriptor(
        scene_id=d.get("scene_id", ""),
        convention=d.get("convention", "unity_lh_yup"),
        unit_scale=d.get("unit_scale", 1.0),
        frames={name: _transform_from_dict(v) for name, v in d.get("frames", {}).items()},
        arena_bounds=d.get("arena_bounds", {}),
        ext=d.get("ext", {}),
    )


def _frame_to_dict(t: Transition) -> dict:
    frame = {
        "observation": t.obs,
        "action": t.action,
        "reward": t.reward,
        "next_observation": t.next_obs,
        "done": t.done,
        "source": Source(t.source).value,
        "info": t.info,
    }
    # 备用字段：仅在被赋值时写入，保持文件紧凑
    for k in _RESERVED_FIELDS:
        v = getattr(t, k)
        if v is not None:
            frame[k] = v
    if t.ext:
        frame["ext"] = t.ext
    return frame


def _frame_from_dict(f: dict) -> Transition:
    return Transition(
        obs=f["observation"],
        action=f["action"],
        reward=f["reward"],
        next_obs=f["next_observation"],
        done=f["done"],
        info=f.get("info", {}),
        source=Source(f.get("source", "model")),
        timestamp=f.get("timestamp"),
        frame_index=f.get("frame_index"),
        agent_id=f.get("agent_id"),
        label=f.get("label"),
        sensor=f.get("sensor"),
        ext=f.get("ext", {}),
    )


def episode_to_record(ep: Episode) -> dict:
    """Episode -> 可 JSON 序列化的 dict。"""
    rec = {
        "format_version": DATA_FORMAT_VERSION,
        "meta": ep.meta,
        "scene": _scene_to_dict(ep.scene) if ep.scene is not None else None,
        "ext": ep.ext,
        "num_frames": len(ep.transitions),
        "frames": [_frame_to_dict(t) for t in ep.transitions],
    }
    return rec


def record_to_episode(rec: dict) -> Episode:
    """dict -> Episode（带版本校验）。"""
    ver = rec.get("format_version")
    if ver != DATA_FORMAT_VERSION:
        raise ValueError(
            f"数据格式版本不符：文件 {ver!r}，当前 {DATA_FORMAT_VERSION!r}。需迁移。"
        )
    scene_rec = rec.get("scene")
    return Episode(
        transitions=[_frame_from_dict(f) for f in rec["frames"]],
        meta=rec.get("meta", {}),
        scene=_scene_from_dict(scene_rec) if scene_rec else None,
        ext=rec.get("ext", {}),
    )


def save_episode(path: str, ep: Episode) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(episode_to_record(ep), f, ensure_ascii=False, indent=2)


def load_episode(path: str) -> Episode:
    with open(path, "r", encoding="utf-8") as f:
        return record_to_episode(json.load(f))
