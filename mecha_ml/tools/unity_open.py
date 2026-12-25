"""用本机安装的 Unity 编辑器打开当前选择的工程。

    python -m mecha_ml.tools.unity_open                  # 打开 unity.local.json 选中的工程
    python -m mecha_ml.tools.unity_open --target demo
    python -m mecha_ml.tools.unity_open --print          # 只显示会用哪个编辑器和工程
"""

from __future__ import annotations

import argparse
import glob
import os
import re
import subprocess
import sys

from ..unity_config import REPO_ROOT, load_unity_config, resolve_target

_HUB_EDITORS = (
    r"C:\Program Files\Unity\Hub\Editor\*\Editor\Unity.exe",
    "/Applications/Unity/Hub/Editor/*/Unity.app/Contents/MacOS/Unity",
)


def project_version(project: str) -> str:
    """读取工程要求的编辑器版本。"""
    path = os.path.join(project, "ProjectSettings", "ProjectVersion.txt")
    if not os.path.exists(path):
        raise ValueError(f"{project} 不是 Unity 工程（缺少 ProjectSettings/ProjectVersion.txt）")
    with open(path, "r", encoding="utf-8-sig") as f:
        return re.search(r"m_EditorVersion:\s*(\S+)", f.read()).group(1)


def find_editor(version: str, configured: str, patterns=_HUB_EDITORS) -> str:
    """优先用配置里指定的编辑器；否则找版本完全一致的，不擅自用别的版本升级工程。"""
    if configured:
        if not os.path.isfile(configured):
            raise ValueError(f"editor 指向的文件不存在：{configured}")
        return configured
    found = sorted(p for pat in patterns for p in glob.glob(pat))
    for p in found:
        if version in re.split(r"[\\/]", p):
            return p
    raise ValueError(
        f"没找到 Unity {version}。已安装：{found or '（未找到）'}。\n"
        "可以在 Unity Hub 里安装该版本，或在 unity.local.json 的 editor 里填要用的 Unity.exe"
        "（换版本打开时 Unity 会升级工程，建议先提交或备份）。")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="unity_open")
    p.add_argument("--target", choices=("demo", "local"))
    p.add_argument("--print", action="store_true", dest="dry", help="只显示，不启动")
    args = p.parse_args(argv)
    try:
        name, t = resolve_target(args.target)
        if not t["project"]:
            raise ValueError(f"还没有设置工程路径：请在 unity.local.json 的 {name}.project 里填写")
        project = os.path.normpath(os.path.join(REPO_ROOT, t["project"]))
        version = project_version(project)
        editor = find_editor(version, load_unity_config()["editor"])
    except ValueError as e:
        print(e)
        return 2
    print(f"目标：{name}\n工程：{project}（{version}）\n编辑器：{editor}")
    if not args.dry:
        subprocess.Popen([editor, "-projectPath", project])
        print("正在打开，加载完后按 Play。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
