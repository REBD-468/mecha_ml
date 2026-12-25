# 契约说明（M0 冻结）

契约版本 `CONTRACT_VERSION = "1.0"`（见 `mecha_ml/version.py`）。
**破坏性改动必须升版并在本文件记录迁移。**

## 三层
| 层 | 接口 | 文件 | 二次开发 |
|---|---|---|---|
| ① 环境 | `FightEnv` | `contracts/env.py` | A 级：自带流程只依赖它 |
| ② 阶段 | `Policy` `Trainer` `Buffer` `RewardFn` `Collector` `Evaluator` | `contracts/*.py` | B 级：换单阶段算法 |
| ③ 流程 | `Pipeline` | `contracts/pipeline.py` | A 级：整体替换；内置 `llm_route` |

## 数据管理层（横切）
| 接口 | 文件 | 职责 |
|---|---|---|
| `DatasetStore` | `contracts/manage.py` | 轨迹数据集（版本化） |
| `ArtifactStore` | `contracts/manage.py` | 产物（checkpoint/模型）+ 血缘 |
| `RunStore` | `contracts/manage.py` | 运行记录（配置+契约/插件版本+血缘+指标） |

本地参考实现 `manage/local_store.py`（一个类同时满足三者）；分布式可拆为独立服务。
详见 `docs/DATA_MANAGEMENT.md`。

## 分布式
进程早经线协议解耦，跨机器 = 换地址 + 换 Store 实现，接口不变。实时控制走 UDP、
产物/数据走可靠通道。节点角色与落地节奏见 `docs/DISTRIBUTED.md`。

## 单一真源
- 空间：`spaces.py` 的 `Space.to_spec()/from_spec()` —— C++ 侧 `native/include/mecha_ml/spaces.h` 按同规格解析。
- 数据：`data/schema.py`，`format_version="1.0"`，每帧带 `source`。
- 线协议：`docs/CSHARP_BRIDGE_PROTOCOL.md`，`protocol="1.0"`。

## 前向兼容（备用字段 + 场景描述）
- **帧级 5 个备用字段**（`Transition`）：`timestamp / frame_index / agent_id / label / sensor`，
  外加开放扩展位 `ext`。默认空，空则序列化省略；**启用任一字段不升版**。
  C++ 侧镜像见 `native/include/mecha_ml/contracts.h` 的 `Transition`。
- **回合级全局场景/坐标描述**（`Episode.scene` = `SceneDescriptor`）：
  `convention / unit_scale / frames{world,arm_base,camera,follower_tcp,…} / arena_bounds / ext`，
  打通 游戏系↔机械臂系↔相机系 的几何对齐（具身/VLA 必需）。详见 `docs/DATA_FORMAT_v1.md`。

## 两级 × 两语言
| | Python 脚本 | C++ 库 |
|---|---|---|
| A 级（整条流程） | 实现 `Pipeline` 或自写循环，只用 `FightEnv` | 链接 `libfightenv`（线协议客户端），纯 C++ |
| B 级（单阶段） | 实现阶段 ABC + `@register` | pybind11 模块实现同接口 + `@register`（kind=pybind11） |

## 注册与选用
```python
from mecha_ml.registry import register
@register("policy", "my_policy")          # kind 默认 python
class MyPolicy(Policy): ...
```
配置里按名选用（见 `configs/builtin_smoke.json`）。注册表项带 `kind`：`python / pybind11 / native`。
`native`（纯 .dll，无 Python 宿主）的进程内加载器是 M1+ 扩展点；进程内 C++ 用 `pybind11`。

## 稳定性约定
- 已冻结方法签名不改；新增能力用新可选方法（带默认实现）。
- `FightEnv` 的 `set_control_mode/read_teleop/last_intervention/close` 为可选，最小实现可不覆写。
- 任何跨进程载荷字段变更 → 升 `protocol`；任何数据字段变更 → 升 `format_version`。
