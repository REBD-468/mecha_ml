# Unity C# 桥接（M1）

把游戏侧接入 `FightEnv` 线协议。**本目录的 .cs 是贴进 Unity 工程用的源码**，不在本仓库编译。

## 文件
- `GameBridge.cs` — 一个 MonoBehaviour，内含两个逻辑角色：
  - `[ArmInputBridge]` 动作入：把 `keys[10]` 写进 `contrl.Neo_PlayerController.new_key_inputs[]`。
  - `[StateExporter]` 状态出：从 `BattleSystem`/`Neo_CharaMoveMaster` 读观测与 info，发 `state` 帧。
- 协议见 `../docs/CSHARP_BRIDGE_PROTOCOL.md`（同步请求/应答模式）。

## 依赖
- `Newtonsoft.Json`（游戏 `References/Newtonsoft.Json.dll` 已含）。

## 接入步骤（在你的 Unity 工程里）
1. 把 `GameBridge.cs` 放进 `Assets/Scripts/`。
2. 场景里建一个空物体，挂上 `GameBridge`。
3. Inspector 里把 `player1`(Neo_PlayerController)、`battle`(BattleSystem) 拖进去。
4. 把所有 `// TODO` 处按你的工程字段接线：
   - `ObservationJson()`：填真实 dist/hp/gauge（务必与 `hello` 的 `obs_spec` 一致）。
   - `ResetRound()`：调用回合重开。
   - `ReadReward/ReadDone/ReadInfo`：从战斗状态读胜负/伤害。
   - `TeleopJson()`：接主臂遥操作时返回其映射的 `keys[10]`。
   - `set_mode`：切换控制权三档。
5. 运行游戏；ML 侧用 `RemoteFightEnv(host, game_port=50101)` 连接；
   或在 `unity.local.json` 里设 `"target": "local"`，用 `python accept_unity.py` 检查接线是否完整（见 `../unity_demo/README.md`）。

## 不开 Unity 的验收（B 类）
`GameBridge.cs` 的行为由 Python 的 `mecha_ml/tools/fake_game.py`（FakeGame）等价实现，
因此可先用 fake_game 验收桥接协议与 `RemoteFightEnv`（见 `../accept_m1.py`）。
Unity 接好后，只需把 `RemoteFightEnv` 指向真实游戏端口即可，ML 侧代码不变。

## 视觉验收（接好 Unity 后，人工）
- ML 发 `keys=[1,0,…]` → 机甲**出拳**（肉眼确认 Fire1 动作）。
- ML 发方向键 → 机甲**移动**。
- 发 `control:reset` → 回合**重开**。
- `observation` 的 hp/dist 随对战**实时变化**。
