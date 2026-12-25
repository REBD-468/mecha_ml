# M2 / B2+ 记录 — LeRobot ACT 接入

状态：**代码完成，CPU 实测通过**；GPU 训练待用户在 Windows N 卡上验收。
验收 `python accept_act.py` = 4/4；`pytest` = 25 passed（无 torch/lerobot 时 17 passed、2 skipped）。

## 1. 目标
把 LeRobot 官方 ACT（Action Chunking Transformer）按 B 级接口接进来，打通「一次预测一段动作」
的序列策略链路，为图像输入 / VLA 铺路。Pipeline、Store、契约零改动。

## 2. 交付物
- `mecha_ml/ml/chunking.py` — 回合切分 + 动作分块 + 补齐标记（纯 Python）。
- `mecha_ml/ml/act_lerobot.py` — trainer / policy = `act_lerobot`（torch、lerobot 延迟导入）。
- `configs/act_train.json`、`accept_act.py`、`tests/test_chunking.py`、`tests/test_act_lerobot.py`。

## 3. 关键决策（ADR-lite）
| # | 背景 | 决策 | 理由 | 状态 |
|---|---|---|---|---|
| D2-5 | 自写 ACT 还是用 LeRobot | 直接用 LeRobot 的 `ACTPolicy` | 与后续 VLA 同一生态，不重复造 | 已落实 |
| D2-6 | `Buffer.all()` 丢失回合边界，且 max_steps 截断时没有 done | 由 `done` 或「next_obs 接不上下一帧 obs」还原边界 | 不改已冻结的 Buffer 契约；动作块不会跨回合 | 已落实 |
| D2-7 | LeRobot 各版本归一化位置不同 | 归一化用本项目编码契约，LeRobot 侧全设 IDENTITY | 0.3.3 / 0.4.4 / 0.7.1 实测同一份代码可用 | 已落实 |
| D2-8 | LeRobot 的 VAE 分支会直接读 `observation.state`，不声明就 KeyError | 同一状态向量同时给 `environment_state` 与 `state` | 前者是无图像时的必填项，后者供 VAE 作条件 | 已落实 |
| D2-9 | 执行几步再重新决策 | 默认 `n_action_steps=1` | Mock 的距离随机游走，整块盲打会变迟钝 | 可配置 |

## 4. 对既有文档/契约的修改
无契约变更（`CONTRACT_VERSION`、`ENCODING_VERSION` 均不变）。README 的「当前状态」已更新。

## 5. 验收结果（CPU，lerobot 0.7.1）
同一份 40 回合示范训练；留出准确率在另外 40 个没见过的回合上算；胜率为 300 场。

| 策略 | 留出按键准确率 | 胜率 | 场均伤害 |
|---|---|---|---|
| random | — | 0.537 | 69.6 |
| bc_linear | 0.9945 | 0.633 | 73.4 |
| bc_torch | 0.9894 | 0.613 | 72.1 |
| act_lerobot（每步重决策） | 0.9759 | 0.657 | 74.0 |
| act_lerobot（时间集成 0.01） | 同上 | 0.640 | 71.9 |
| act_lerobot（整块执行 8 步） | 同上 | 0.597 | 68.1 |

怎么读这张表：
- 300 场胜率的标准误约 ±0.03，**三种克隆策略之间的胜率差异不显著**，不能说 ACT 更强。
- ACT 的模仿准确率反而略低。Mock 的最优打法只看当前距离，简单模型就够；
  ACT 的优势要到真实游戏（连招、前后摇）或图像观测里才有机会体现。

## 6. 遗留与下一步
- 用户侧（Windows N 卡，lerobot 环境）：`python accept_act.py`，确认输出 `device=cuda`。
- 当前只支持 0/1 按键动作和状态观测；连续关节角、图像输入等 FightEnv 提供相应数据后再加。
- M1 的 A 类（真 Unity 接线）仍待完成，它是取得有意义的 ACT 对照结果的前提。
- 之后可做：后训练 DAgger（`source=human` 帧与 INTERVENTION 模式的契约已预留）。
