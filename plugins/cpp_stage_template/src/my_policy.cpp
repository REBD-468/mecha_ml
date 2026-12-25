// C++ 阶段插件模板（B 级二次开发，pybind11 形态）。
//
// 演示：用 C++ 实现一个 Policy（与 Python 的 Policy 鸭子类型兼容：提供 act/reset/save/load），
// 编译成 Python 扩展模块 `_core`，再由 cpp_stage_plugin/__init__.py 注册（kind=pybind11）。
//
// 这正是 M4「选修提效」的机制：把热点（如优先回放 Buffer / 推理）换成 C++ 实现，
// 接口不变、配置一行切换，可直接测速对比。
#include <pybind11/pybind11.h>
#include <pybind11/stl.h>

#include <string>
#include <vector>

namespace py = pybind11;

class CppRulePolicy {
public:
    CppRulePolicy(int action_dim, double attack_dist)
        : action_dim_(action_dim), attack_dist_(attack_dist) {}

    // obs 是 Python dict：{"dist":[...], ...}；返回 list[int]（MultiBinary 动作）
    std::vector<int> act(const py::dict& obs) {
        double dist = obs["dist"].cast<std::vector<double>>().at(0);
        std::vector<int> a(action_dim_, 0);
        if (dist < attack_dist_) {
            a[0] = 1;              // Fire1 出拳
        } else {
            a[action_dim_ - 1] = 1;  // 右（靠近）
        }
        return a;
    }

    void reset() {}
    void save(const std::string&) {}
    void load(const std::string&) {}

private:
    int action_dim_;
    double attack_dist_;
};

PYBIND11_MODULE(_core, m) {
    m.doc() = "mecha_ml C++ 阶段插件模板";
    py::class_<CppRulePolicy>(m, "CppRulePolicy")
        .def(py::init<int, double>(), py::arg("action_dim"), py::arg("attack_dist") = 4.0)
        .def("act", &CppRulePolicy::act)
        .def("reset", &CppRulePolicy::reset)
        .def("save", &CppRulePolicy::save)
        .def("load", &CppRulePolicy::load);
}
