# 开发进度（多设备交接）

> 每次会话结束前由 `/handoff` 更新。新会话开始先读这里。各里程碑的详细记录见 `docs/journal/`。

## 当前状态

- 版本：0.1.0，契约版本 1.0
- 最后更新：2026-12-29 · 设备：cloud（Claude 工作区，无 GPU、无 Unity）
- 测试：`pytest` 42 项全部通过（CPU，lerobot 0.7.1，.NET 8）；五个验收脚本全部通过（`accept_unity.py` 用 headless 版本）

## 已完成

- [x] M0 契约层 + 参考桩 + MockEnv
- [x] M1 桥接的 Python 侧、fake_game、`GameBridge.cs` 源码
- [x] Unity 对战 demo（`unity_demo/`）：核心与桥接已和 Python 联调，三种策略均能学会
- [x] `unity.local.json` 切换自带 demo / 本机 Unity 游戏（`env="unity"`）
- [x] 采集器：接管帧保存人类实际执行的动作（`info.executed_action`）；评估器：单回合步数上限 `max_steps` 与 `timeout_rate`
- [x] M1.5 网络版 DataNode（HTTP）
- [x] M2 `bc_linear`（纯 Python）、`bc_torch`（PyTorch）
- [x] M2 B2+ `act_lerobot`（LeRobot ACT），lerobot 0.3.3 / 0.4.4 / 0.7.1 上均通过

## 待验证（需要特定设备）

- [ ] 【N 卡 + lerobot 环境】`python accept_act.py` 输出 `device=cuda` 且 4/4
- [ ] 【Unity】打开 `unity_demo` 按 Play，确认画面和键盘正常，再运行 `python accept_unity.py`（View 代码未在真实 Unity 中编译过）
- [ ] 【Unity + 游戏工程】把 `csharp_bridge/GameBridge.cs` 接进游戏工程，按 `csharp_bridge/README.md` 做视觉验收
- [ ] 【Mac Pro】在真机上运行 DataNode，由 Windows 跨机器推送一次 run（目前只做过本机回环）

## 下一步

- [ ] 完成 M1 的真 Unity 接线（ACT 与简单 BC 要在真实游戏里对比才有意义）
- [ ] 后训练 DAgger：用 `source=human` 的接管帧继续训练（可用 `unity_demo` 作环境，需先在 demo 实现 `set_mode` 与接管，接管时回传 `executed_action`；demo 难度也要提高，现有策略已 100% 胜率）
- [ ] 实时流式双端口模式（接主臂高频遥操作时）
- [ ] M4 C++ 提效实现（选修）

## 设备备注

| 设备 | 系统 | 仓库路径 | 备注 |
|---|---|---|---|
| cloud | Linux | — | 只有 CPU；能跑全部测试，不能验 GPU / Unity / 硬件 |
| DELL | Windows | `C:\Users\DELL\Documents\mecha_ml\mecha_ml` | 已装 Unity 6000.3.31f1、6000.7.1f1；可能没有 N 卡（未见 NVIDIA 目录，待确认）；lerobot 环境待填 |

其他设备首次运行 `/handoff` 时补上。

## 决策记录

- 2026-12-25：多设备同步采用与 lean-trainer 相同的做法：Git 为唯一渠道，SessionStart 自动拉取，`/resume` 接续，`/handoff` 收尾。
- 2026-12-25：`runs/` 不进 Git，跨设备共享数据与模型走 DataNode。
- 更早的决策见 `docs/journal/` 各篇的 ADR 表。
