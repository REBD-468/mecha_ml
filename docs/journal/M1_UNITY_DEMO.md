# M1 补充记录 — Unity 对战 demo

状态：**代码完成；对战核心与桥接已实测**。Unity 编辑器内的画面与键盘操作待用户验收。

## 1. 目标
在真实游戏接线之前，提供一个仓库自带、能在 Unity 里直接按 Play 的对战环境，跑通
「Unity 游戏 ⇄ UDP ⇄ 采集 → 训练 → 对战」。

## 2. 交付物
- `unity_demo/` — Unity 工程 + `headless/` 命令行版本。
- `accept_unity.py`、`tests/test_unity_demo.py`（无 .NET SDK 时跳过）。
- `configs/unity_bc.json`、`configs/unity_act.json`。

## 3. 关键决策（ADR-lite）
| # | 背景 | 决策 | 理由 | 状态 |
|---|---|---|---|---|
| D1-5 | Unity 代码难以自动测试 | 规则与桥接写成纯 C#，Unity 只负责画面 | 同一份代码可用 .NET 编译并与 Python 联调 | 已落实 |
| D1-6 | 收到动作后何时回 state | 推进 6 个 tick **之后**再回 | 立刻回复会让伤害、奖励与动作错位 | 已落实 |
| D1-7 | 场景文件难以手写和合并 | 按 Play 时由代码生成全部物体 | 免搭场景，Git 冲突少 | 已落实 |
| D1-8 | 没有真人时也要能采集 | teleop 默认来自规则示范者，按 H 换成键盘 | 自动化与真人示范共用一条链路 | 已落实 |
| D1-9 | 观测增加 `enemy_windup` | 由握手的 obs_spec 声明 | 示范者靠它决定防御；Python 侧零改动，不升协议版本 | 已落实 |
| D1-10 | 既要用 demo，也要用本机游戏 | `env="unity"` + 每台设备一份 `unity.local.json` 选目标；握手时核对 `scene_id` | 训练配置共用；防止连错对象后混入错误数据 | 已落实 |

## 4. 实测（headless，CPU，30 局示范、2599 帧）
| 策略 | 留出按键准确率 | 胜率 |
|---|---|---|
| 示范者 | — | 1.00（300 场） |
| 随机 | — | 0.39（300 场） |
| bc_linear | 0.989 | 1.00（200 场） |
| bc_torch | 0.996 | 1.00（200 场） |
| act_lerobot | 0.987 | 1.00（200 场） |

训练后的策略明显强于随机；但三者都已满分，**本 demo 太简单，不能用来比较算法优劣**。

## 5. 对真实游戏接线的启示
`csharp_bridge/GameBridge.cs` 接线时需要处理（demo 中已有可参考的写法，见 `BridgeSession.cs`）：
- 它在写入按键后立刻回 state，动作尚未生效，应推进若干帧后再回。
- `ReadDone()` 占位恒为 false，不实现的话评估会一直循环。
- `TeleopJson()` 占位恒为全 0，不实现的话采到的示范没有意义。

## 6. 遗留与下一步
- 用户在 Unity 里按 Play，运行 `python accept_unity.py`，并目视确认画面与键盘操作。
- 以本 demo 为环境做后训练 DAgger（需实现 `set_mode` 与接管）。
