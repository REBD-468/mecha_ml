"""Unity demo 的对战规则与桥接：编译无界面版本并跑完整验收。没装 .NET SDK 时跳过。"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _has_sdk():
    if not shutil.which("dotnet"):
        return False
    out = subprocess.run(["dotnet", "--list-sdks"], capture_output=True, text=True).stdout
    return any(int(line.split(".")[0]) >= 8 for line in out.splitlines() if line[:1].isdigit())


@pytest.mark.skipif(not _has_sdk(), reason="需要 .NET SDK 8 或更高")
def test_headless_demo_passes_acceptance(tmp_path):
    subprocess.run(
        ["dotnet", "build", os.path.join(ROOT, "unity_demo", "headless"), "-c", "Release",
         "-o", str(tmp_path / "out"), f"-p:BaseIntermediateOutputPath={(tmp_path / 'obj').as_posix()}/"],
        check=True, capture_output=True, timeout=300)
    game = subprocess.Popen(
        ["dotnet", str(tmp_path / "out" / "MechaDemoHeadless.dll"), "0"],
        stdout=subprocess.PIPE, text=True)
    try:
        port = game.stdout.readline().strip().split("=")[1]
        r = subprocess.run([sys.executable, os.path.join(ROOT, "accept_unity.py"),
                            "--target", "demo", "--port", port],
                           capture_output=True, timeout=300,
                           env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        assert r.returncode == 0, r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")
    finally:
        game.kill()
        game.wait()
