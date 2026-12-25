"""内置参考桩实现 + 内置 LLM 路线流程。

import 本包即把所有参考实现登记进注册表（副作用式注册）。
这些是「可跑通的最小实现」，真实算法（PyTorch/LeRobot/C++）在后续里程碑按同接口替换。
"""

from . import random_policy  # noqa: F401
from . import memory_buffer  # noqa: F401
from . import bc_trainer  # noqa: F401
from . import rewards  # noqa: F401
from . import collector  # noqa: F401
from . import evaluator  # noqa: F401
from . import llm_route_pipeline  # noqa: F401
from .. import envs  # noqa: F401  # 触发 MockFightEnv 注册
from ..manage import local_store  # noqa: F401  # 触发本地数据管理注册
from ..manage import http_store   # noqa: F401  # 触发网络数据管理注册(*_store="http")
from .. import ml  # noqa: F401  # 触发真·BC(bc_linear) 注册（纯 Python）
