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
docs/            C# 桥接协议、数据格式、契约说明
tests/           端到端冒烟测试
```

## 当前状态
M0 = 契约 + 参考桩 + MockEnv。真实训练（PyTorch/LeRobot）、真实游戏环境（C# 桥接）、
C++ 提效实现分别在 M1/M2/M4 落地，均**复用本层已冻结的接口**。
