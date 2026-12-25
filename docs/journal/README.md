# 开发记录（journal）

每个里程碑一份记录，便于复盘与升级。约定每份至少包含：

1. **目标**：本里程碑要达成什么。
2. **交付物**：产出的文件/模块清单。
3. **关键决策（ADR-lite）**：背景 → 决策 → 理由 → 状态。
4. **对既有文档/契约的修改建议与落实**：表格（建议来源 / 内容 / 落实情况 / 落实位置）。
5. **验收结果**：脚本/测试输出，视觉或硬件验收项（如有）。
6. **遗留与下一步**。

版本留痕由代码侧配合：`mecha_ml/version.py` 的 `CONTRACT_VERSION`，以及数据管理层
（`manage/`）记录每次 run 的 `contract_version` 与各插件 `content_hash`（见 `docs/DATA_MANAGEMENT.md`）。

记录：
- [M0.md](M0.md) — 契约层
- [M1.md](M1.md) — Unity C# 桥接 + 真实 FightEnv（B 类：不开 Unity 可验收）
- [M1_UNITY_DEMO.md](M1_UNITY_DEMO.md) — 仓库自带的 Unity 对战 demo
- [M2.md](M2.md) — 真实训练（B1 纯 Python BC + B2 PyTorch BC）
- [M2_ACT.md](M2_ACT.md) — B2+ LeRobot ACT 接入（动作分块序列策略）
- [M1_5.md](M1_5.md) — 网络版 DataNode（A：HTTP，blob+内容寻址+分块）
