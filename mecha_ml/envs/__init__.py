"""环境实现。MockFightEnv（M0 本地玩具）；RemoteFightEnv（M1 线协议客户端）；unity（按配置选 demo / 本机游戏）。"""

from .mock_env import MockFightEnv
from .remote_env import RemoteFightEnv
from . import unity_env  # noqa: F401  # 注册 env="unity"

__all__ = ["MockFightEnv", "RemoteFightEnv"]
