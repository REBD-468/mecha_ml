// mecha_ml / contracts.h — 阶段/环境/流程契约的 C++ 镜像。
//
// 用途：
//  (1) B 级 pybind11 插件：用 C++ 实现某阶段接口，pybind11 暴露后按 kind=pybind11 注册；
//  (2) A 级纯 C++ 流程：实现/消费 Env（经线协议客户端 libfightenv）自跑循环。
// 这些纯虚接口与 Python 的 contracts/*.py 一一对应。实现随 M2/M4 落地。
#pragma once

#include <array>
#include <map>
#include <memory>
#include <string>
#include <vector>

#include "spaces.h"

namespace mecha_ml {

using Obs = Value;              // 观测（Dict/Box…）
using Action = Value;           // 动作（MultiBinary(10) 等）
using Metrics = std::map<std::string, double>;

enum class Source { Model, Human, Teleop, Script };
enum class ControlMode { Shadow, Autonomy, Intervention };

// 刚体变换 + 全局场景描述（与 Python types.py 对齐）
struct Transform {
    std::array<double, 3> translation{0, 0, 0};
    std::array<double, 4> rotation_quat{0, 0, 0, 1};  // xyzw
    std::string parent = "world";
};
struct SceneDescriptor {
    std::string scene_id;
    std::string convention = "unity_lh_yup";
    double unit_scale = 1.0;
    std::map<std::string, Transform> frames;  // world/arm_base/camera/follower_tcp…
    std::map<std::string, std::string> ext;
};

struct Transition {
    Obs obs;
    Action action;
    double reward = 0.0;
    Obs next_obs;
    bool done = false;
    Source source = Source::Model;
    std::map<std::string, double> info;  // 数值型 info（win/damage…）

    // 5 个备用字段（前向兼容；与 Python 一致）
    double timestamp = 0.0;                       // 备用①
    long long frame_index = -1;                   // 备用②
    std::string agent_id;                         // 备用③
    std::map<std::string, std::string> label;     // 备用④
    std::map<std::string, std::string> sensor;    // 备用⑤
    std::map<std::string, std::string> ext;       // 开放扩展位
};

struct StepResult {
    Obs obs;
    double reward = 0.0;
    bool done = false;
    std::map<std::string, double> info;
};

struct Checkpoint {
    std::string path;
    std::map<std::string, std::string> meta;
};

// ① 环境
class Env {
public:
    virtual ~Env() = default;
    virtual std::shared_ptr<Space> observation_space() const = 0;
    virtual std::shared_ptr<Space> action_space() const = 0;
    virtual Obs reset() = 0;
    virtual StepResult step(const Action& a) = 0;
    virtual void set_control_mode(ControlMode) {}
    virtual Action read_teleop() { return {}; }
    virtual bool last_intervention() const { return false; }
    virtual void close() {}
};

// ② 阶段
class Policy {
public:
    virtual ~Policy() = default;
    virtual Action act(const Obs& obs) = 0;
    virtual void reset() {}
    virtual void save(const std::string&) {}
    virtual void load(const std::string&) {}
};

class Buffer {
public:
    virtual ~Buffer() = default;
    virtual void add(const Transition&) = 0;
    virtual std::vector<Transition> sample(int n) = 0;
    virtual size_t size() const = 0;
};

class Trainer {
public:
    virtual ~Trainer() = default;
    virtual Checkpoint fit(Buffer& dataset,
                           const std::map<std::string, double>& cfg) = 0;
};

class Evaluator {
public:
    virtual ~Evaluator() = default;
    virtual Metrics evaluate(Policy& policy, Env& env, int n) = 0;
};

// ③ 流程
class Pipeline {
public:
    virtual ~Pipeline() = default;
    virtual std::map<std::string, double> run(Env& env,
                                              const std::string& json_cfg) = 0;
};

}  // namespace mecha_ml
