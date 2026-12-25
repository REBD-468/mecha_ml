# CLAUDE.md — 给 Claude Code 的项目说明

本项目在**多台电脑**上用 Claude Code 开发。Git 仓库是唯一的同步渠道：每次会话开始先拉取、读进度；结束前更新进度并推送。

## 会话开始（必做）

1. `git pull --ff-only`（SessionStart hook 会自动执行；失败时先处理原因再继续，不要强推或丢弃改动）
2. 读 `docs/PROGRESS.md`：看“当前状态”“待验证”“下一步”“设备备注”
3. 跑 `python -m pytest tests -q`，确认在这台机器上是绿的（没装 torch / lerobot 时相关测试会跳过，属正常）

也可以直接运行 `/resume`。

## 会话结束（必做）

运行 `/handoff`：更新 `docs/PROGRESS.md` → 跑测试 → 提交 → 推送。
不要把未提交的改动留在某一台电脑上；做到一半也要提交（用 `wip:` 前缀）。

## 两种记录的分工

- `docs/PROGRESS.md`：**现在**停在哪、下一步、每台设备能做什么。每次会话都更新，保持简短。
- `docs/journal/`：每个里程碑一份，记录目标、决策、验收结果。里程碑完成时写，格式见 `docs/journal/README.md`。

## 硬性约束

- **契约已冻结**：不改 `mecha_ml/contracts/` 已有方法的签名；新能力用带默认实现的可选方法。
  破坏性改动须升对应版本号（`CONTRACT_VERSION` / `ENCODING_VERSION` / `format_version` / 线协议 `protocol`），并在 `docs/CONTRACTS.md` 或对应文档写迁移说明。
- **核心零依赖**：不装任何第三方包也能 import 并跑通 MockEnv 流程。torch / lerobot 只能在 `fit()` / `load()` 等函数内延迟导入。
- 新算法以插件形式加入：实现阶段 ABC + `@register(类别, 名字)`，流程代码不改。
- 训练代码只经 Buffer / Store 契约取数据和存产物，不直接碰网络或固定路径。
- 文件读写显式 `encoding="utf-8"`；代码须在 Windows 上可用。

## 不随 Git 同步的内容

`runs/`（数据集、checkpoint、运行记录）不进仓库。要跨设备共享时用网络版 DataNode（`"store": "http"`，见 `docs/journal/M1_5.md`）。

## 结构

见 `README.md` 的“目录”；ML 实现在 `mecha_ml/ml/`，真实游戏的桥接源码在 `csharp_bridge/`，自带的 Unity demo 在 `unity_demo/`。
`unity_demo/Assets/Scripts/Core/` 不得引用 UnityEngine（headless 版本与测试要编译它）。

## 验收脚本

| 脚本 | 内容 | 需要 |
|---|---|---|
| `accept_m0.py` | 契约层 | 无 |
| `accept_m1.py` | 桥接（用 fake_game 代替 Unity） | 无 |
| `accept_a.py` | 网络版 DataNode（本机回环） | 无 |
| `accept_unity.py` | Unity 连接：`--target demo` 验自带 demo，`--target local` 验本机游戏接线 | Unity，或 .NET SDK 8+ 跑 `unity_demo/headless` |
| `accept_act.py` | LeRobot ACT，同时显示是否用上 GPU | torch、lerobot |

## 提交信息

中英文均可，前缀：`feat:` `fix:` `docs:` `test:` `wip:`。
