"""核心数据类型（单一真源）。

Obs/Action 刻意保持宽松（Any）：M0 用纯 Python 结构（dict / list[int]）即可跑通；
真实实现里 Obs 可含图像张量、Action 可为关节角向量，由 Space 约束其形状。

前向兼容：
- Transition 带 **5 个备用字段** + 开放扩展位 `ext`，首次使用无需升级契约版本。
- Episode 带 **全局场景/坐标描述** `scene`（SceneDescriptor）+ `ext`。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

Obs = Any
Action = Any
Metrics = dict  # str -> float


class Source(str, Enum):
    """一帧数据的来源。后训练（DAgger）靠它区分「模型帧 / 人类纠正帧」。"""

    MODEL = "model"       # 策略自己产生
    HUMAN = "human"       # 人类纠正（接管）产生
    TELEOP = "teleop"     # 主臂遥操作示范
    SCRIPT = "script"     # 脚本/规则产生


class ControlMode(str, Enum):
    """主从机械臂的控制权三档（见 docs/CSHARP_BRIDGE_PROTOCOL.md）。"""

    SHADOW = "shadow"              # 从臂跟随主臂（遥操作采集）
    AUTONOMY = "autonomy"         # 从臂跟随策略（推理/评估）
    INTERVENTION = "intervention"  # 平时策略，手抓主臂即接管（DAgger 纠偏）


# ---------------------------------------------------------------------------
# 全局场景 / 坐标变换描述（第 3 条需求）
# ---------------------------------------------------------------------------
@dataclass
class Transform:
    """一个坐标系相对其 parent 的刚体变换。

    rotation_quat 为四元数 (x, y, z, w)。translation 单位由 SceneDescriptor.unit_scale 定义。
    """

    translation: tuple[float, float, float] = (0.0, 0.0, 0.0)
    rotation_quat: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 1.0)
    parent: str = "world"


@dataclass
class SceneDescriptor:
    """全局场景与坐标系描述（每回合/每会话一份）。

    关键用途：打通 **游戏世界系 ↔ 机械臂工作空间系 ↔ 相机系** 的对齐，
    这是具身/VLA 把游戏观测与真实机械臂动作放到同一几何框架里的前提
    （Unity 多为左手 Y-up，机器人常用右手 Z-up，必须显式声明换算）。
    """

    scene_id: str = ""
    convention: str = "unity_lh_yup"   # 坐标系约定：如 unity_lh_yup / ros_rh_zup
    unit_scale: float = 1.0            # 1 游戏单位 = unit_scale 米
    # 命名坐标系 → 其相对 parent 的变换（如 world/arm_base/camera/follower_tcp/arena）
    frames: dict[str, Transform] = field(default_factory=dict)
    arena_bounds: dict = field(default_factory=dict)   # 场地边界/安全区（min/max 等）
    ext: dict = field(default_factory=dict)            # 开放扩展位


# ---------------------------------------------------------------------------
# 转移 / 回合
# ---------------------------------------------------------------------------
@dataclass
class Transition:
    """一步转移。

    末尾 5 个字段为**备用字段**（第 2 条需求）：当前默认 None/空，预留给后续能力，
    首次启用不破坏已有数据与接口版本。`ext` 为完全开放的扩展字典。
    """

    obs: Obs
    action: Action
    reward: float
    next_obs: Obs
    done: bool
    info: dict = field(default_factory=dict)
    source: Source = Source.MODEL

    # --- 5 个备用字段（前向兼容）---
    timestamp: float | None = None    # 备用①：采样时间戳（秒）
    frame_index: int | None = None    # 备用②：全局帧序号
    agent_id: str | None = None       # 备用③：多智能体/多角色/多玩家标识
    label: dict | None = None         # 备用④：后训练标注（偏好/优劣/纠偏强度等）
    sensor: dict | None = None        # 备用⑤：额外传感器通道（图像句柄/力觉/音频等）
    ext: dict = field(default_factory=dict)  # 开放扩展位（任意键值）


@dataclass
class Episode:
    """一个回合。"""

    transitions: list[Transition] = field(default_factory=list)
    meta: dict = field(default_factory=dict)
    scene: SceneDescriptor | None = None     # 全局场景/坐标描述（第 3 条）
    ext: dict = field(default_factory=dict)   # 回合级开放扩展位

    def __len__(self) -> int:
        return len(self.transitions)


@dataclass
class Checkpoint:
    """训练产物的句柄。"""

    path: str
    meta: dict = field(default_factory=dict)
