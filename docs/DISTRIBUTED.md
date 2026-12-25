# 分布式架构（UDP 之上）

契约优先的回报：进程早已用线协议解耦，跨机器只是「换地址 + 换 Store 实现」，接口不变。

## 节点角色
| 节点 | 职责 | 典型部署 |
|---|---|---|
| **GameNode** | Unity + C# 桥接（机甲对战） | 每个孩子一台 |
| **ActorNode** | 策略推理 + 遥操作，产出轨迹 | 与孩子同处（连机械臂） |
| **LearnerNode** | 集中训练，产出 checkpoint | GPU 服务器（共享） |
| **DataNode** | 数据管理服务（DatasetStore/ArtifactStore/RunStore） | 中心存储 |
| **Coordinator** | 调度、看板、模型库 | 中心 |

经典 **actor–learner** 形态：多 ActorNode 并行采集 → 中央 LearnerNode 训练（类 Ape-X / IMPALA），
教学上直接呈现「分布式训练」。

## 按流量选传输（关键）
| 流量 | 传输 | 原因 |
|---|---|---|
| 实时控制回路（action/state 帧） | **UDP**（局域网） | 低延迟、可丢（最新值优先 + seq 号） |
| 轨迹 / 数据集 / 模型产物 / 运行记录 | **可靠通道**（TCP/gRPC/对象存储/消息队列） | 不可丢不可乱序；**禁止用裸 UDP 传产物** |

即：热环路用 UDP，数据管理流量用可靠通道。两类流量分别落在 `FightEnv` 与 `*Store` 契约后面，
本就分离。

## 映射到契约（零接口改动）
- `FightEnv` → 远程客户端：地址从回环改为 `host:port`（握手 `hello` 协商 obs/act/scene）。
- `DatasetStore/ArtifactStore/RunStore` → 网络实现（如 gRPC/HTTP + 对象存储），注册为
  `dataset_store="grpc"` 等，配置按名切换。
- Pipeline 代码不变。

## 落地节奏
- M0（现在）：本地回环 UDP 设计 + 地址可配置 + 本地 Store 参考实现。
- M1：真实 GameNode（Unity 桥接）+ 可寻址 `FightEnv`。
- M6（可选）：网络 Store + 多 ActorNode 并行采集 + 中央 Learner。
