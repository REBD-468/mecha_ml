// mecha_ml / spaces.h — Space 抽象的 C++ 镜像（与 Python spaces.py 同一真源）。
//
// 规格序列化与 Python 的 Space.to_spec()/from_spec() 完全一致（JSON），
// 保证两语言对齐。此处只给接口与 spec 约定，实现随 M4 落地。
#pragma once

#include <map>
#include <memory>
#include <string>
#include <vector>

namespace mecha_ml {

// 中立 spec 的类型标签（与 Python 的 "type" 字段取值一致）
// "discrete" | "multibinary" | "box" | "dict"
enum class SpaceType { Discrete, MultiBinary, Box, Dict };

// 值的轻量变体：离散用 int，按键/向量用 vector，组合用 map。
// （M4 实现可换成更紧凑的表示；此处以可读性优先。）
struct Value {
    std::vector<double> vec;                 // Box / MultiBinary（0/1）
    int discrete = 0;                        // Discrete
    std::map<std::string, Value> dict;       // Dict
};

class Space {
public:
    virtual ~Space() = default;
    virtual SpaceType type() const = 0;
    virtual Value sample() const = 0;
    virtual bool contains(const Value& v) const = 0;
    // 序列化为与 Python 一致的中立 JSON 字符串
    virtual std::string to_spec() const = 0;
    // 由中立 spec 反序列化（工厂）
    static std::shared_ptr<Space> from_spec(const std::string& json_spec);
};

}  // namespace mecha_ml
