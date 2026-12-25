# Python 阶段插件模板（B 级二次开发）

演示用纯 Python 实现一个阶段接口（这里是 `Policy`）并接入内置流程。

## 步骤
1. 实现接口并用 `@register(category, name)` 注册（见 `my_policy.py`）。
2. 确保模块被 import（在你的包 `__init__.py` 里 import，或命令行前先 import）。
3. 配置里按名选用：
   ```json
   "policy": { "name": "my_rule_policy", "params": { "attack_dist": 3.5 } }
   ```
4. 验证已注册：`python -c "import my_policy; from mecha_ml.registry import available; print(available('policy'))"`

## 可替换的阶段
`policy / trainer / buffer / reward / collector / evaluator`，以及整条 `pipeline`（A 级）。
接口定义见 `mecha_ml/contracts/`，约定见 `docs/CONTRACTS.md`。
