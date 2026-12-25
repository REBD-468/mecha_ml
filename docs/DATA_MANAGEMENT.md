# 数据管理（轨迹 / 产物 / 版本 / 血缘）

把机器学习的**数据集、产物、二次开发插件版本**统一纳入管理，用 **lineage（血缘）** 串联，
保证可复现、可追溯、防契约/插件漂移。契约见 `contracts/manage.py`，参考实现 `manage/local_store.py`。

## 管什么
| 对象 | 结构 | 版本锚点 |
|---|---|---|
| 数据集（轨迹集合） | `DatasetRef` | 内容哈希（content_hash） |
| 产物（checkpoint/模型/onnx） | `ArtifactRef` | 文件哈希 |
| 运行记录（一次 run） | `RunRecord` | run_id |
| 二次开发插件 | `PluginVersion` | 名/类别/kind/版本/源码或二进制哈希 |

## 血缘（lineage）
一条 `RunRecord` 记录：
- `config`（完整配置）
- `contract_version`（契约版本，防接口漂移）
- `plugins`（本次用到的每个阶段插件的版本 + 内容哈希，防算法漂移）
- `dataset`（训练用的数据集版本）
- `artifact`（产出的模型，含 `produced_by_run` / `trained_on_dataset`）
- `parent_run`（后训练基于哪个 run）

于是可回答：**「这个会赢的模型，是谁用哪版数据、哪版算法、在什么契约下训出来的？」**
以及把后训练链条一路回溯到最初的数据集。

## 三类 Store 契约
- `DatasetStore`：`put_episode / commit / get_dataset / list_datasets / load_episodes`
- `ArtifactStore`：`put / get_artifact / list_artifacts`
- `RunStore`：`record / get_run / list_runs / lineage`

一个实现可同时满足三者（`LocalDataManager`），也可拆成独立服务分布式部署（见 DISTRIBUTED.md）。

## 用法（内置流程自动接入）
配置里加 `manage` 段即启用（见 `configs/managed_run.json`）：
```json
"manage": { "store": "local", "root": "runs/managed",
            "dataset_id": "kid_alice", "artifact_id": "alice_policy",
            "parent_run": "" }
```
运行后在 `<root>/` 下得到 `datasets/ artifacts/ runs/`，并可：
```python
mgr = build("dataset_store", "local", root="runs/managed")
mgr.list_datasets(); mgr.list_artifacts(); mgr.lineage("<run_id>")
```

## 教学价值
对照「改数据 → 重训 → 胜率变化」时，血缘让孩子看得见**每个版本的因果**；
也让「规则 AI vs 学习 AI」「这版 vs 上版」有据可查、可回放。
