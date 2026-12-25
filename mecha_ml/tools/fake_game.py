"""fake_game —— Unity 游戏侧的替身模拟器（同步请求/应答线协议）。

作用：在**不启动 Unity、不接机械臂**的情况下，让 `RemoteFightEnv` 端到端跑通桥接协议，
从而对 M1 的 B 类（集成胶水）做程序验收。内部用 MockFightEnv 产生对战动力学。

它扮演的就是未来 Unity 里 `GameBridge.cs` 的角色（hello/reset/action→state）。

CLI:
    python -m mecha_ml.tools.fake_game --port 50101
"""

from __future__ import annotations

import argparse
import json
import socket

from ..data.schema import _scene_to_dict
from ..envs.mock_env import MockFightEnv
from ..types import ControlMode, SceneDescriptor, Transform

PROTOCOL = "1.0"


def default_scene() -> dict:
    return _scene_to_dict(SceneDescriptor(
        scene_id="arena_01",
        convention="unity_lh_yup",
        unit_scale=1.0,
        frames={
            "arm_base": Transform((0.3, 0.0, 0.2), (0, 0, 0, 1), "world"),
            "camera": Transform((0.0, 1.2, -2.0), (0, 0, 0, 1), "world"),
            "follower_tcp": Transform((0.0, 0.0, 0.1), (0, 0, 0, 1), "arm_base"),
        },
        arena_bounds={"min": [-5, 0, -5], "max": [5, 3, 5]},
    ))


class FakeGame:
    """Unity 替身。bind 一个 UDP 端口，按协议应答。"""

    def __init__(self, host: str = "127.0.0.1", port: int = 0, seed: int = 0,
                 scene: dict | None = None):
        self.env = MockFightEnv(seed=seed)
        self.scene = scene or default_scene()
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind((host, int(port)))
        self.sock.settimeout(0.5)
        self.port = self.sock.getsockname()[1]
        self._running = False

    def _state_frame(self, obs, reward, done, info) -> dict:
        return {
            "type": "state",
            "observation": obs,
            "reward": reward,
            "done": done,
            "info": info,
            "teleop": self.env.read_teleop(),
        }

    def _handle(self, msg: dict, addr) -> None:
        t = msg.get("type")
        if t == "hello":
            self.sock.sendto(json.dumps({
                "type": "hello", "protocol": PROTOCOL,
                "obs_spec": self.env.observation_space.to_spec(),
                "act_spec": self.env.action_space.to_spec(),
                "scene": self.scene,
            }).encode("utf-8"), addr)
        elif t == "control":
            cmd = msg.get("cmd")
            if cmd == "reset":
                obs = self.env.reset()
                self.sock.sendto(
                    json.dumps(self._state_frame(obs, 0.0, False, {})).encode("utf-8"), addr)
            elif cmd == "set_mode":
                self.env.set_control_mode(ControlMode(msg.get("control_mode", "autonomy")))
                # 不应答（fire-and-forget）
        elif t == "action":
            obs, reward, done, info = self.env.step(msg["keys"])
            self.sock.sendto(
                json.dumps(self._state_frame(obs, reward, done, info)).encode("utf-8"), addr)

    def serve_forever(self) -> None:
        self._running = True
        while self._running:
            try:
                data, addr = self.sock.recvfrom(65536)
            except socket.timeout:
                continue
            except OSError:
                break
            try:
                self._handle(json.loads(data.decode("utf-8")), addr)
            except (json.JSONDecodeError, KeyError):
                continue

    def stop(self) -> None:
        self._running = False
        try:
            self.sock.close()
        except OSError:
            pass


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="fake_game")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=50101)
    p.add_argument("--seed", type=int, default=0)
    args = p.parse_args(argv)
    g = FakeGame(host=args.host, port=args.port, seed=args.seed)
    print(f"fake_game 监听 {args.host}:{g.port}（Ctrl+C 退出）")
    try:
        g.serve_forever()
    except KeyboardInterrupt:
        g.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
