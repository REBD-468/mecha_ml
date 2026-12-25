"""RemoteFightEnv —— 通过线协议(UDP)连接真实游戏（或 fake_game 模拟器）的环境客户端。

同步请求/应答模式：发 action/control，收 state（见 docs/CSHARP_BRIDGE_PROTOCOL.md）。
这是 A 级二次开发「语言中立环境边界」的 Python 落地；C++ 可照同协议另写一份。

不开 Unity 时：对接 `mecha_ml.tools.fake_game.FakeGame`，即可端到端验收桥接。
"""

from __future__ import annotations

import json
import socket

from ..contracts.env import FightEnv
from ..spaces import Space
from ..types import Action, ControlMode, Obs
from ..registry import register

PROTOCOL = "1.0"


@register("env", "remote")
class RemoteFightEnv(FightEnv):
    def __init__(
        self,
        host: str = "127.0.0.1",
        game_port: int = 50101,
        player: int = 1,
        timeout: float = 5.0,
    ):
        self.addr = (host, int(game_port))
        self.player = int(player)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("0.0.0.0", 0))
        self.sock.settimeout(timeout)
        self._seq = 0
        self._mode = ControlMode.AUTONOMY
        self._last_teleop: Action | None = None
        self._last_intervened = False
        self.scene: dict | None = None
        self._handshake()

    # --- 线协议原语 ---
    def _send(self, obj: dict) -> None:
        self.sock.sendto(json.dumps(obj).encode("utf-8"), self.addr)

    def _recv(self) -> dict:
        data, _ = self.sock.recvfrom(65536)
        return json.loads(data.decode("utf-8"))

    def _handshake(self) -> None:
        self._send({"type": "hello", "protocol": PROTOCOL})
        msg = self._recv()
        if msg.get("type") != "hello" or msg.get("protocol") != PROTOCOL:
            raise RuntimeError(f"握手失败: {msg}")
        self.observation_space = Space.from_spec(msg["obs_spec"])
        self.action_space = Space.from_spec(msg["act_spec"])
        self.scene = msg.get("scene")

    def _absorb(self, st: dict) -> None:
        self._last_teleop = st.get("teleop")
        self._last_intervened = bool(st.get("info", {}).get("intervened", False))

    # --- FightEnv 契约 ---
    def reset(self) -> Obs:
        self._send({"type": "control", "cmd": "reset"})
        st = self._recv()
        self._absorb(st)
        return st["observation"]

    def step(self, action: Action) -> tuple[Obs, float, bool, dict]:
        self._seq += 1
        self._send({
            "type": "action", "seq": self._seq, "player": self.player,
            "keys": list(action), "control_mode": self._mode.value,
        })
        st = self._recv()
        self._absorb(st)
        return st["observation"], st.get("reward", 0.0), st.get("done", False), st.get("info", {})

    def set_control_mode(self, mode: ControlMode) -> None:
        self._mode = ControlMode(mode)
        # 同步模式下 set_mode 不期待应答（fire-and-forget）
        self._send({"type": "control", "cmd": "set_mode", "control_mode": self._mode.value})

    def read_teleop(self) -> Action:
        if self._last_teleop is not None:
            return self._last_teleop
        n = getattr(self.action_space, "n", 10)
        return [0] * n

    def last_intervention(self) -> bool:
        return self._last_intervened

    def close(self) -> None:
        try:
            self.sock.close()
        except OSError:
            pass
