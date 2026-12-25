---
description: 在这台电脑上接着之前的开发进度继续
---

1. 运行 `git pull --ff-only`（若失败，先报告原因，不要强推或丢弃改动）。
2. 阅读 `CLAUDE.md` 和 `docs/PROGRESS.md`。
3. 运行 `git status --short`，若有上次遗留的未提交改动，告诉我。
4. 运行 `python -m pytest tests -q`。
5. 用五行以内告诉我：当前进度、上次停在哪里、这台设备能做“待验证”里的哪些事（例如有 N 卡可验 GPU，装了 Unity 可做接线）、建议本次先做什么。等我确认后再开始改代码。

$ARGUMENTS
