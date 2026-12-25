"""命令行入口：按配置构建环境与流程并端到端运行。

    python -m mecha_ml.cli --config configs/builtin_smoke.json
    python -m mecha_ml.cli --config configs/unity_bc.json --unity local   # 临时换 Unity 目标
    python -m mecha_ml.cli --list           # 列出已注册插件
"""

from __future__ import annotations

import argparse
import json
import sys

from . import builtin  # noqa: F401  # 触发注册
from .config import load_config
from .registry import available, build
from .unity_config import apply_target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mecha-ml")
    parser.add_argument("--config", "-c", help="配置文件（.json / .yaml）")
    parser.add_argument("--list", action="store_true", help="列出已注册插件并退出")
    parser.add_argument("--unity", choices=("demo", "local"),
                        help="连接自带 demo 还是本机 Unity 游戏（默认看 unity.local.json）")
    args = parser.parse_args(argv)

    if args.list:
        print(json.dumps(available(), ensure_ascii=False, indent=2))
        return 0

    if not args.config:
        parser.error("需要 --config（或用 --list）")

    cfg = apply_target(load_config(args.config), args.unity)

    env_cfg = cfg["env"]
    env = build("env", env_cfg["name"], **env_cfg.get("params", {}))

    pipe_cfg = cfg["pipeline"]
    pipeline = build("pipeline", pipe_cfg["name"])
    results = pipeline.run(env, pipe_cfg.get("params", {}))
    env.close()

    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
