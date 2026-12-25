# native/ — C++ 中立绑定与提效层

这里是契约的 C++ 一侧（与 Python 同一真源），服务两类二次开发：

- **B 级 pybind11 插件**：用 C++ 实现 `contracts.h` 里的某个阶段接口（如 `Policy`/`Buffer`），
  经 pybind11 暴露成 Python 扩展模块，在 Python 侧 `@register(..., kind="pybind11")` 后按名启用。
  调用方与纯 Python 实现无差别——这就是 M4「选修提效」的机制。
- **A 级纯 C++ 流程**：实现 `wire_protocol.h` 定义的线协议客户端（libfightenv），
  直接用 C++ 消费 `Env`、自跑训练/推理循环，**无需 Python 宿主**（典型：具身 VLA）。

## 头文件（规格镜像，M0 已冻结）
- `include/mecha_ml/spaces.h` — Space 抽象，`to_spec/from_spec` 与 Python 同格式。
- `include/mecha_ml/contracts.h` — Env / Policy / Buffer / Trainer / Evaluator / Pipeline 纯虚接口。
- `include/mecha_ml/wire_protocol.h` — 线协议常量与键位语义。

## 实现状态
M0 只冻结头文件（接口）。实现在后续里程碑：
- M4：pybind11 优先回放 Buffer（sum-tree）、C++ 推理运行时，前后测速。
- M1/M5：libfightenv 线协议客户端（供纯 C++ A 级流程）。

构建用 CMake + scikit-build（见 `plugins/cpp_stage_template/`）。
