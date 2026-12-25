# C++ 阶段插件模板（B 级二次开发，pybind11）

用 C++ 实现一个阶段接口，编译成 Python 扩展，和纯 Python 实现一样被内置流程调用。
这是 M4「Python 做胶水、C++ 提效」选修轨道的落地样式。

## 结构
```
cpp_stage_template/
  CMakeLists.txt            构建（pybind11 + 契约头）
  pyproject.toml            scikit-build-core 打包
  src/my_policy.cpp         C++ 实现 + pybind11 绑定 -> 模块 _core
  cpp_stage_plugin/__init__.py  注册 shim（kind=pybind11）
```

## 构建与使用
```bash
cd plugins/cpp_stage_template
pip install .            # 需要已安装 cmake 与编译器
python -c "import cpp_stage_plugin; from mecha_ml.registry import available; print(available('policy'))"
# 之后在配置里：
#   "policy": { "name": "cpp_rule_policy", "params": { "attack_dist": 3.5 } }
```

## 要点
- C++ 类不必继承 Python ABC，提供同名方法（act/reset/save/load）即满足契约（鸭子类型）。
- 注册时 `kind=Kind.PYBIND11`，注册表与 python 实现同路解析。
- 热路径数据建议走 numpy/zero-copy（本模板用 list 以求简；大张量场景见 native/README.md）。
- 纯 C++、无 Python 宿主的 A 级流程走线协议（libfightenv），不走本模板。
