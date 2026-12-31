# 数据格式 v1

单一真源：`mecha_ml/data/schema.py`，`format_version = "1.0"`。

## 一个 Episode（回合）
```json
{
  "format_version": "1.0",
  "meta": { "index": 0, "source": "teleop" },
  "scene": {
    "scene_id": "arena_01",
    "convention": "unity_lh_yup",
    "unit_scale": 1.0,
    "frames": {
      "world":        { "translation": [0,0,0],    "rotation_quat": [0,0,0,1], "parent": "world" },
      "arm_base":     { "translation": [0.3,0,0.2], "rotation_quat": [0,0,0,1], "parent": "world" },
      "camera":       { "translation": [0,1.2,-2],  "rotation_quat": [0,0,0,1], "parent": "world" },
      "follower_tcp": { "translation": [0,0,0.1],   "rotation_quat": [0,0,0,1], "parent": "arm_base" }
    },
    "arena_bounds": { "min": [-5,0,-5], "max": [5,3,5] },
    "ext": {}
  },
  "ext": {},
  "num_frames": 2,
  "frames": [
    {
      "observation":      { "dist": [2.3], "hp_self": [78.0], "hp_enemy": [45.0], "gauge": [30.0] },
      "action":           [0,1,0,0,0,0, 0,0,0,0],
      "reward":           5.0,
      "next_observation": { "dist": [2.6], "hp_self": [78.0], "hp_enemy": [40.0], "gauge": [31.0] },
      "done":             false,
      "source":           "teleop",
      "info":             { "win": false, "damage_dealt": 5.0, "damage_taken": 0.0, "intervened": false },

      "timestamp":        null,
      "frame_index":      null,
      "agent_id":         null,
      "label":            null,
      "sensor":           null,
      "ext":              {}
    }
  ]
}
```
> 备用字段为 null/空时**序列化会省略**以保持文件紧凑；此处列全是为了说明「槽位已预留」。

## 帧级备用字段（5 个，前向兼容）
| 字段 | 预留用途 | 首次可能启用的阶段 |
|---|---|---|
| `timestamp` | 采样时间戳（秒），对齐多传感器/延迟分析 | M1 实时闭环 |
| `frame_index` | 全局帧序号 | M1 |
| `agent_id` | 多智能体/多角色/双人对战标识 | 关卡 5 对抗 |
| `label` | 后训练标注（偏好投票、优劣、纠偏强度） | 关卡 4 后训练 |
| `sensor` | 额外传感器通道（图像句柄、力觉、音频） | M2 带图像 / VLA |
| （`ext`） | 完全开放的扩展字典，任意键值 | 随时 |

启用任一字段**不升 `format_version`**（旧读取器忽略未知字段，新字段有默认值）。

## 全局场景 / 坐标描述 `scene`（SceneDescriptor）
打通 **游戏世界系 ↔ 机械臂工作空间系 ↔ 相机系** 的几何对齐，具身/VLA 必需
（Unity 多为左手 Y-up，机器人常右手 Z-up，须显式声明换算）。
- `convention`：坐标系约定（`unity_lh_yup` / `ros_rh_zup` …）。
- `unit_scale`：1 游戏单位 = 多少米。
- `frames`：命名坐标系 → 相对其 `parent` 的刚体变换（`translation` + `rotation_quat` xyzw）。
  常用：`world` / `arm_base` / `camera` / `follower_tcp` / `arena`。
- `arena_bounds`：场地边界/安全区。`ext`：开放扩展。

## 字段约定
- `observation` 键与 `FightEnv.observation_space`（Dict）一致，值为 list（与 Box 对齐）。
- `action` 为 MultiBinary(10)（游戏按键）或 Box 向量（VLA 关节角）——由 `action_space` 决定。
- **`source`（每帧）**：`model` / `human` / `teleop` / `script`。
  后训练（DAgger）据此筛「人类纠正帧」；`info.intervened=true` 的帧采集时自动记为 `human`，
  其 `action` 为人类实际执行的动作（取自 `info.executed_action`）。
- `info` 承载环境真值（胜负/伤害/KO），奖励函数与评估器可直接取用。

## 与 LeRobot 的关系
字段命名与 LeRobot 的 `observation.*` / `action` / `reward` / `done` 约定对齐。
M0 用 JSON（可读、零依赖）；M2 接入真实训练时，按同一字段语义导出为 LeRobot dataset
（parquet + 视频分离），**schema 语义不变**，只换存储后端。

## 版本
破坏性字段变更须升 `format_version` 并在本文件追加迁移说明。
