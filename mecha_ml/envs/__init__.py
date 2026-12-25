"""环境实现。MockFightEnv（M0 本地玩具）；RemoteFightEnv（M1 线协议客户端）。"""

from .mock_env import MockFightEnv
from .remote_env import RemoteFightEnv

__all__ = ["MockFightEnv", "RemoteFightEnv"]
