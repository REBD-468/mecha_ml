// mecha_ml / wire_protocol.h — 与 C# 游戏对接的线协议常量（C++ 侧）。
// 与 docs/CSHARP_BRIDGE_PROTOCOL.md 单一真源一致。
// 用于纯 C++ 的 A 级流程：实现 libfightenv（线协议客户端）即可脱离 Python。
#pragma once

#include <string>

namespace mecha_ml::wire {

inline constexpr char PROTOCOL_VERSION[] = "1.0";

// 动作键位（keys[10] 的语义，对应游戏 new_key_inputs[]）
inline constexpr int KEY_FIRE1 = 0;
inline constexpr int KEY_FIRE6 = 5;
inline constexpr int KEY_UP = 6;
inline constexpr int KEY_DOWN = 7;
inline constexpr int KEY_LEFT = 8;
inline constexpr int KEY_RIGHT = 9;
inline constexpr int NUM_KEYS = 10;

// 帧类型 / 字段名（与 JSON 载荷一致）
inline constexpr char MSG_ACTION[] = "action";
inline constexpr char MSG_STATE[] = "state";
inline constexpr char MSG_CONTROL[] = "control";
inline constexpr char MSG_HELLO[] = "hello";

inline constexpr char MODE_SHADOW[] = "shadow";
inline constexpr char MODE_AUTONOMY[] = "autonomy";
inline constexpr char MODE_INTERVENTION[] = "intervention";

inline constexpr char CMD_RESET[] = "reset";
inline constexpr char CMD_SET_MODE[] = "set_mode";

// 默认本机回环端口（可配置）
inline constexpr int PORT_ACTION_DOWN = 50101;  // ML -> 游戏
inline constexpr int PORT_STATE_UP = 50102;     // 游戏 -> ML

}  // namespace mecha_ml::wire
