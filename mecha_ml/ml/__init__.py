"""ML 实现（真·算法）。

- encoding：观测→特征、动作表示的编码契约（单一真源，带版本）。
- bc_linear：依赖轻量(纯 Python)的真·行为克隆（B1），CPU 可跑、随处可跑。
  真·PyTorch/LeRobot 版(B2)后续按同接口加入，走 GPU、通向 VLA。
"""

from . import encoding  # noqa: F401
from . import bc_linear  # noqa: F401
from . import bc_torch   # noqa: F401  # torch 延迟导入，无 torch 也可 import 与注册

__all__ = ["encoding", "bc_linear", "bc_torch"]
