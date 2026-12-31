# C# 桥接协议（环境 API 在游戏侧的落地契约）— v1

本协议是 `FightEnv` 的「线」层：Unity(C#) 游戏 ↔ 外部 ML 进程(Python/C++)。
它是**语言中立**的——任何能收发这些 JSON 帧的语言都能实现/消费环境，这也是纯 C++
A 级流程可脱离 Python 运行的根据。M1 落地 Unity 侧组件：`GameBridge`（内含 `ArmInputBridge`
动作入 / `StateExporter` 状态出 两个逻辑角色）。

## 为什么需要桥接？谁与谁通信？
不是 C# 本身需要桥接，而是**两个独立进程/语言运行时**之间必须有约定边界：
- 一端：**Unity 游戏进程**（C#/Mono，复用的 `Assembly-CSharp.dll`）。
- 另一端：**ML 进程**（Python/C++，跑策略推理/训练/LeRobot）。

二者不能直接互调函数（不同进程、不同运行时）。桥接 = 游戏侧那一小段 C# 代码，把游戏
内部状态翻译成本协议的 JSON 帧收发。**机械臂连在 ML 进程这一侧**（LeRobot 走串口/USB），
不直接连游戏。完整链路：`机械臂 ⇄ ML进程 ⇄ 【本协议】 ⇄ Unity游戏(机甲)`。
桥接只负责中间「游戏 ⇄ ML」这一段。不改游戏战斗逻辑，仅新增输入源与观测出口。

## 两种传输模式
- **同步请求/应答（默认，env.step 用）**：单一游戏 UDP 端口，ML 发 `action/control`，
  游戏对**来源地址**回 `state`。实现最简，localhost/LAN 下足够。`RemoteFightEnv` 与
  `fake_game` 用此模式——因此**不开 Unity 也能端到端验收**。
- **流式解耦（实时 30–60Hz，可选）**：两个端口（动作下行 `PORT_ACTION_DOWN` / 状态上行
  `PORT_STATE_UP`），用于游戏内实时遥操作/自主，状态按游戏步长持续上行。

## 传输
- 默认：**UDP**（本机回环，低延迟），两个端口：动作下行、状态上行。
- 备选：WebSocket / 共享内存（同一套 JSON 载荷，M4 为高频场景提供共享内存实现）。
- 频率：状态上行与游戏固定步长一致（建议 30–60 Hz）；动作下行每步一帧。
- 帧为 UTF-8 JSON，一帧一包。

## 下行：动作帧（ML → 游戏，写入 `new_key_inputs[]`）
```json
{
  "type": "action",
  "seq": 1024,
  "player": 1,
  "keys": [0,1,0,0,0,0, 0,0,0,1],
  "control_mode": "autonomy"
}
```
- `keys`：长度 10 = MultiBinary(10)，对应游戏 `new_key_inputs[0..9]`：
  索引 0–5 = Fire1–6，6=上，7=下，8=左，9=右。
- `control_mode`：`shadow` | `autonomy` | `intervention`（主从控制权三档）。
  Unity 侧据此决定把 `new_key_inputs[]` 的来源设为「主臂/策略/策略+人类抢权」。

## 上行：状态帧（游戏 → ML，对应 observation + info + reward）
```json
{
  "type": "state",
  "seq": 1024,
  "tick": 377,
  "observation": {
    "dist":     [2.3],
    "hp_self":  [78.0],
    "hp_enemy": [45.0],
    "gauge":    [30.0]
  },
  "reward": 5.0,
  "done": false,
  "info": {
    "win": false, "ko": false,
    "damage_dealt": 5.0, "damage_taken": 0.0,
    "intervened": false,
    "round": 1
  },
  "teleop": [0,0,0,0,0,0, 0,0,0,1]
}
```
- `observation` 字段名与 `FightEnv.observation_space`（Dict）键一一对应，值为 list（与 Box 对齐）。
- `teleop`：当前主臂遥操作动作（采集/接管用）；`FightEnv.read_teleop()` 返回它。
- `info.intervened`：该步是否发生人类接管 → 采集器据此把帧 source 记为 `human`。
- `info.executed_action`：`intervened=true` 时**必填**，长度 10，为该步人类实际执行的按键；
  采集器存它而不是策略下发的动作，缺少时会报错。
- 可选 `observation.image`：Base64/共享内存句柄（VLA 用），M2+ 启用。

## 控制帧（ML → 游戏，回合与模式控制）
```json
{ "type": "control", "cmd": "reset" }
{ "type": "control", "cmd": "set_mode", "control_mode": "intervention" }
```
- `reset` → 对应 `FightEnv.reset()`；游戏重开一回合并回一帧 `state`。

## 握手与版本
- 连接后首帧交换：
  ```json
  {
    "type": "hello", "protocol": "1.0",
    "obs_spec": { "...": "Space.to_spec()" },
    "act_spec": { "...": "Space.to_spec()" },
    "scene": { "scene_id": "arena_01", "convention": "unity_lh_yup", "unit_scale": 1.0,
               "frames": { "world": {"translation":[0,0,0],"rotation_quat":[0,0,0,1],"parent":"world"},
                           "arm_base": {"translation":[0.3,0,0.2],"rotation_quat":[0,0,0,1],"parent":"world"},
                           "camera": {"translation":[0,1.2,-2],"rotation_quat":[0,0,0,1],"parent":"world"} },
               "arena_bounds": {"min":[-5,0,-5],"max":[5,3,5]} },
    "ext": {}
  }
  ```
  `obs_spec/act_spec` 用 `Space.to_spec()` 的中立规格；`scene` 用 `SceneDescriptor`（见 DATA_FORMAT_v1.md），
  双方据此校验对齐并建立坐标换算。
- `protocol` 不符即拒绝，避免字段漂移。
- 所有帧均可携带开放 `ext` 字段；状态帧可携带帧级备用字段（如 `timestamp`、`sensor`）。

## 映射到游戏源码
- 动作下行 → 写 `contrl/Neo_PlayerController.new_key_inputs[]`（`ArmInputBridge`）。
- 状态上行 ← 从 `BattleSystem` / `Neo_CharaMoveMaster` 读血量、距离、胜负（`StateExporter`）。
- 不改动战斗逻辑，仅新增这两个 MonoBehaviour 作为输入源与观测出口。
