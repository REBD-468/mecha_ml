# Unity 对战 demo

一个最小的机甲对战游戏，用来跑通「游戏 ⇄ Python 训练」整条链路。
画面全部由代码生成（方块机甲），没有外部素材，也不需要搭场景。
它是教学用的替身，**不是**真实游戏；真实游戏的接线见 `../csharp_bridge/README.md`。

## 打开
1. Unity Hub → Add → 选择本目录 `unity_demo`。工程版本为 Unity 6.3 LTS（6000.3）；用其他版本时按提示选择本机已装的版本。
2. 打开后直接按 **Play**（默认的空场景即可）。
3. 用鼠标点一下 Game 窗口再操作键盘；中文输入法请切到英文。

## 操作
| 键 | 作用 | 协议里的键位 |
|---|---|---|
| A / D | 后退 / 前进 | 8 / 9 |
| J | 轻击：快，射程短 | 0 |
| K | 重击：慢，伤害高 | 1 |
| L | 防御：只受 20% 伤害，不能移动 | 2 |
| I | 必杀：能量满时可用 | 3 |
| H | 示范来源：规则示范者 ⇄ 键盘 | — |
| T | ML 控制时全速运行 | — |
| R | 从 ML 控制回到本地试玩 | — |

Fire5、Fire6、上、下保留在协议里，本 demo 没有使用。

## 切换：自带 demo / 本机 Unity 游戏
把仓库根目录的 `unity.example.json` 复制为 `unity.local.json`（不进 Git，每台设备各自设置）：
- `target`：`demo` 用本工程，`local` 用你自己的 Unity 游戏（需已接好 `../csharp_bridge/GameBridge.cs`）。
- `local.project`：游戏工程的文件夹，路径用 `/`。`port` 要与 `GameBridge` 的 `listenPort` 一致。
- `editor`：留空则自动查找 Unity Hub 里与工程版本一致的编辑器；也可填某个 `Unity.exe` 的完整路径。

临时切换不用改文件：下面的训练命令加 `--unity local`，验收脚本加 `--target local`。
用 `python -m mecha_ml.tools.unity_open` 可直接打开当前选中的工程。
连接时会核对对方是不是所选目标，不符会报错；两边的数据集也分开保存。

## 连接 Python
保持 Unity 在 Play 状态，在仓库根目录运行：
```bash
python accept_unity.py                                  # 验收：握手/移动/攻击/回合/训练
python -m mecha_ml.cli --config configs/unity_bc.json   # 采集 20 局 → 训练 → 对战 10 局
python -m mecha_ml.cli --config configs/unity_act.json  # 同上，用 LeRobot ACT
```
实时速度下采集 20 局约 3–4 分钟，按 T 加速后只要几秒。

**用自己的打法训练**：先按 H 切到「键盘」，再运行 `unity_bc.json`，采集期间由你操作机甲。
此时不要按 T。

## 规则要点
- 每回合最多 30 秒；一方血量归零或时间到时结束，血量高的一方获胜。
- 游戏逻辑 60 次/秒；ML 每 6 个 tick（0.1 秒）决策一次。收到动作 → 推进 6 个 tick → 回传结果。
- 观测：`dist`、`hp_self`、`hp_enemy`、`gauge`、`enemy_windup`（敌人是否正在出招前摇）。

## 代码
```
Assets/Scripts/Core/   规则、AI、桥接、UDP（纯 C#，不依赖 Unity）
Assets/Scripts/View/   画面、键盘、界面
headless/              同一套 Core 的命令行版本，不开 Unity 也能训练和测试（需 .NET SDK 8+）
```

## 目前没有做
- `set_mode`（shadow / autonomy / intervention）：收到后忽略，`intervened` 恒为 false。做 DAgger 时再加。
