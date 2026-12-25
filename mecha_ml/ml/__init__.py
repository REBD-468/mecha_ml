"""ML 实现（真·算法）。

- encoding：观测→特征、动作表示的编码契约（单一真源，带版本）。
- bc_linear：依赖轻量(纯 Python)的真·行为克隆（B1），CPU 可跑、随处可跑。
- bc_torch：PyTorch 小 MLP 行为克隆（B2），可上 GPU。
- chunking：回合切分 + 动作分块（序列策略的数据准备，纯 Python）。
- act_lerobot：LeRobot ACT（B2+），一次预测一段动作，通向 VLA。
"""

from . import encoding  # noqa: F401
from . import bc_linear  # noqa: F401
from . import bc_torch   # noqa: F401  # torch 延迟导入，无 torch 也可 import 与注册
from . import chunking  # noqa: F401
from . import act_lerobot  # noqa: F401  # torch/lerobot 延迟导入，同上

__all__ = ["encoding", "bc_linear", "bc_torch", "chunking", "act_lerobot"]
