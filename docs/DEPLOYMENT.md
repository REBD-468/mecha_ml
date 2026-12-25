# 部署拓扑（硬件角色）

记录项目的真机部署决策，配合 `docs/DISTRIBUTED.md`（角色定义）与 `docs/journal/`（过程记录）。

## 现有机器
| 机器 | 规格要点 | 角色 |
|---|---|---|
| **Windows 主力机**（当前开发/项目所在） | 跑 Windows 版游戏；若有 NVIDIA 显卡→可重训练 | 开发 + **游戏终端(GameNode)** + **重训练(LearnerNode)** + 机械臂遥操作(ActorNode) |
| **Apple Mac Pro 2013（“垃圾桶”，闲置）** | Xeon E5 多核 + **双 AMD FirePro（无 CUDA/无 MPS）** + Thunderbolt2；最高 macOS Monterey | **DataNode**(数据/产物/运行记录/模型库/血缘) + **Coordinator/看板** + **CPU 小模型 LearnerNode**；可选第二遥操作工位 |

## 关键约束（务必遵守）
- **Mac Pro 只能 CPU 跑 PyTorch**（Intel+AMD，无 CUDA、无 MPS=仅 Apple 芯片）。
  → 适合：服务、推理、**小模型行为克隆(CPU 可行)**。
  → 不适合：重训练、VLA。重训练放 NVIDIA 机或云 GPU。
- 游戏优先用 **Windows 版**（已有构建），避免在 Mac 上重做 macOS 构建。

## 为什么这样分
扬长避短：游戏+重训练在有 GPU、有现成游戏的 Windows；Mac 当安静常开的“数据与模型中心+小模型训练工”。
因环境与 `*Store` 均为网络化契约，新机接入**不改业务代码**（见 DISTRIBUTED.md）。

## 待办（让 Mac 真正对外服务）
- 现 DataNode 为本地文件版 `LocalDataManager`。需补**网络版 Store**（HTTP/TCP，实现同样
  `DatasetStore/ArtifactStore/RunStore` 契约），使 Windows 可向 Mac 推数据集/产物/运行记录。
  该件可在无真机下用回环端到端验收（M1.5 候选）。

## 待确认
- Windows 主力机是否有 NVIDIA 显卡：有→重训练放它；无→云 GPU 或暂不做 VLA。
