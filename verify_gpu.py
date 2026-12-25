"""在 conda lerobot 环境里验证 GPU 训练（如 RTX 4060）。

    python verify_gpu.py

期望：训练设备=cuda、模仿准确率>0.9，并打印显卡名与耗时。
若打印 CPU，说明装的还是 CPU 版 torch——按步骤重装 CUDA 版。
"""

from __future__ import annotations

import sys
import time


def main() -> int:
    try:
        import torch
    except ImportError:
        print("未安装 torch。请先在 lerobot 环境里安装 CUDA 版 torch（见安装步骤）。")
        return 2

    cuda = torch.cuda.is_available()
    dev_name = torch.cuda.get_device_name(0) if cuda else "CPU"
    print(f"torch {torch.__version__} | cuda 可用? {cuda} | 编译CUDA {torch.version.cuda} | 设备: {dev_name}")

    from mecha_ml import builtin  # noqa: F401
    from mecha_ml.registry import build

    env = build("env", "mock", max_steps=60, seed=0)
    coll = build("collector", "rollout")
    buf = build("buffer", "memory")
    for e in coll.collect(env, lambda o: env.read_teleop(),
                          {"episodes": 60, "max_steps": 60, "source": "teleop"}):
        buf.extend(e)

    t0 = time.time()
    ck = build("trainer", "bc_torch").fit(
        buf, {"epochs": 200, "lr": 0.01, "hidden": 64, "device": "auto", "out_dir": "runs"})
    dt = time.time() - t0
    print(f"训练设备={ck.meta['device']}  模仿准确率={ck.meta['final_acc']}  "
          f"epochs=200  用时={dt:.1f}s  样本={ck.meta['num_samples']}")

    pol = build("policy", "bc_torch")
    pol.load(ck.path)
    m = build("evaluator", "winrate").evaluate(pol, build("env", "mock", max_steps=60, seed=0), 60)
    print(f"训练后胜率={round(m['win_rate'], 3)}")

    if ck.meta["device"] != "cuda":
        print("❌ 未用上 GPU：确认已安装 CUDA 版 torch（torch.cuda.is_available() 应为 True）。")
        return 1
    print("✅ GPU 训练确认通过（RTX 4060 可训练我们的 BC；ACT/小 VLA 也可，注意 8GB 显存）。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
