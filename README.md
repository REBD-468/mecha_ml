# mecha_ml — 机甲对战机器学习教学平台（M0：契约层）

SO-ARM101 机械臂 × Unity 机甲对战游戏，面向儿童的机器学习教学平台。
本里程碑 **M0** 只交付并冻结「环境 API + 插件契约」，并提供参考桩与 Mock 环境，
使**整条内置流程在没有游戏、没有机械臂的情况下也能端到端跑通**。

## 设计总纲
- **契约先行、模态无关**：观测/动作用统一 `Space` 抽象（离散按键 ↔ 连续关节角共存）。
- **两级二次开发**：A 级换整条流程（`Pipeline`，典型 VLA）；B 级换单阶段核心算法（`Policy/Trainer/...`）。
- **两种语言形态**：每级都支持 Python 脚本与 C++ 库（见 `native/` 与 `plugins/`）。
- **Python 为核，C++ 为选修提效层**，C# 游戏本体原样复用。

## 快速自测（零依赖）
```bash
cd d:/projects/VRAST/mecha_ml
python -m mecha_ml.cli --config configs/builtin_smoke.json
# 或
python -m pytest tests/ -q
```
预期：内置 LLM 路线流程在 `MockFightEnv` 上走完「采集 → 训练(桩) → 推理 → 评估」，打印指标。

## 目录
```
mecha_ml/        契约与参考实现（纯 stdlib，可运行）
  spaces.py      Space 抽象（单一真源）
  registry.py    注册表（含 python/pybind11/native 的 kind）
  contracts/     三层契约：env / policy / trainer / buffer / reward / collector / evaluator / pipeline
  data/          数据格式 v1（含 source 标记、版本号、LeRobot 兼容）
  envs/          MockFightEnv
  builtin/       参考桩实现 + 内置 LLMRoutePipeline
configs/         示例配置
native/          C++ 中立绑定（头文件镜像 + 线协议）
plugins/         Python / C++ 插件模板
unity_demo/      可直接按 Play 的 Unity 对战 demo（含不开 Unity 的命令行版本）
docs/            C# 桥接协议、数据格式、契约说明
tests/           端到端冒烟测试
```

## 多设备开发（Claude Code）
Git 仓库是唯一同步渠道。在仓库根目录（本文件所在目录）启动 Claude Code：
- 开始：自动 `git pull`，输入 `/resume` 查看进度并接着做
- 结束：输入 `/handoff`，更新 `docs/PROGRESS.md`、跑测试、提交并推送

新设备第一次使用：`git clone` 后在仓库根目录启动即可。约定见 `CLAUDE.md`。

## 本机配置（不提交）
`unity.local.json` 决定连接哪个 Unity，内容因电脑而异，所以不进 Git；仓库只提交模板 `unity.example.json`。
新设备上复制一份再修改（不创建也可以，默认连接自带 demo）：
```powershell
Copy-Item unity.example.json unity.local.json     # Mac / Linux：cp unity.example.json unity.local.json
```
| 字段 | 含义 |
|---|---|
| `target` | `demo` = 自带的 `unity_demo`；`local` = 本机的 Unity 游戏工程 |
| `editor` | `Unity.exe` 的完整路径；留空则自动查找与工程版本一致的编辑器 |
| `demo.project` / `local.project` | 工程文件夹，路径用 `/`；相对路径从仓库根目录算起 |
| `*.host` / `*.port` | 游戏监听的地址和端口；`local.port` 要与 `GameBridge` 的 `listenPort` 一致 |

字段名写错会直接报错。以后增加字段时，要同时更新模板和这张表。用法见 `unity_demo/README.md`。

## 当前状态
- M0 契约 + 参考桩 + MockEnv：完成。
- M1 C# 桥接：Python 侧与 `GameBridge.cs` 完成；自带 Unity 对战 demo（`unity_demo/`）；真实游戏接线待本地完成。
- M1.5 网络版 DataNode：完成。
- M2 真实训练：`bc_linear`、`bc_torch`、`act_lerobot`（LeRobot ACT）完成。
- M4 C++ 提效实现：未开始。

均**复用 M0 已冻结的接口**，过程记录见 `docs/journal/`。
