"""① 环境契约 FightEnv —— 游戏当成 gym 式环境。

这是**最稳定的接口**，也是 A 级二次开发（自带 VLA 流程）的唯一依赖。
模态无关：观测/动作用 Space 描述，离散按键与连续关节角共用一套。

语言中立：真实环境是 C# 游戏那套线协议的客户端（见 docs/CSHARP_BRIDGE_PROTOCOL.md），
因此纯 C++ 的流程也可照协议自实现 env 客户端，脱离 Python 运行。
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from ..spaces import Space
from ..types import Action, ControlMode, Obs


class FightEnv(ABC):
    # 子类必须设置这两个属性（观测/动作空间规格）
    observation_space: Space
    action_space: Space

    @abstractmethod
    def reset(self) -> Obs:
        """开始一个新回合，返回初始观测。"""

    @abstractmethod
    def step(self, action: Action) -> tuple[Obs, float, bool, dict]:
        """执行一步，返回 (下一观测, 奖励, 是否结束, 附加信息 info)。"""

    # --- 以下为可选能力，默认给出安全实现，Mock/最小实现可不覆写 ---

    def set_control_mode(self, mode: ControlMode) -> None:
        """切换主从控制权三档（SHADOW/AUTONOMY/INTERVENTION）。默认无操作。"""

    def read_teleop(self) -> Action:
        """读取主臂遥操作产生的动作（采集示范 / 接管纠偏用）。"""
        raise NotImplementedError("该环境未提供遥操作流")

    def last_intervention(self) -> bool:
        """最近一步是否发生了人类接管（INTERVENTION 档位下用于打 source 标记）。"""
        return False

    def close(self) -> None:
        """释放资源（关闭连接等）。默认无操作。"""
