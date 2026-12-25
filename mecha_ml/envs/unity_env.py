"""env="unity"：按配置连接自带 demo 或本机 Unity 游戏，两者走同一线协议。"""

from __future__ import annotations

from ..registry import register
from ..unity_config import DEMO_SCENE_ID, resolve_target
from .remote_env import RemoteFightEnv


@register("env", "unity")
def build_unity_env(target: str | None = None, host: str | None = None,
                    port: int | None = None, **kwargs) -> RemoteFightEnv:
    """target / host / port 不填时取 unity.local.json 的设置。"""
    name, t = resolve_target(target)
    host, port = host or t["host"], int(port or t["port"])
    try:
        env = RemoteFightEnv(host=host, game_port=port, **kwargs)
    except OSError as e:      # 超时，或 Windows 上端口无人监听时的连接重置
        raise ConnectionError(
            f"连不上 Unity（目标 {name}，{host}:{port}）。请先在 Unity 里按 Play。") from e
    # 两边默认同端口：核对身份，避免把 demo 的数据当成真实游戏的（或相反）
    scene_id = (env.scene or {}).get("scene_id")
    if (scene_id == DEMO_SCENE_ID) != (name == "demo"):
        env.close()
        raise RuntimeError(
            f"目标是 {name}，但 {host}:{port} 上运行的是 scene_id={scene_id!r}。"
            "请在正确的 Unity 工程里按 Play，或修改 unity.local.json 的 target / port。")
    return env
