<p align="center"><img src="assets/super-kaoruko.png" width="156" alt="Super-Kaoruko portrait"></p>

# Super-Kaoruko / 超级薰子

**v1.0.0 — Final authorized character edition**

**超级薰子**（Super-Kaoruko）是一款非官方的 Windows Q 版桌宠，以《薰香花朵凛然绽放》（花薰凛然）中的和栗薰子（Kaoruko Waguri）为角色，带有 Codex 额度监控、Token 用量、专注计时（番茄钟）和动画陪伴功能。

An unofficial Kaoruko Waguri desktop pet for Windows, inspired by *The Fragrant Flower Blooms with Dignity* (Kaoru Hana wa Rin to Saku), with a Codex CLI usage monitor, focus timer, animated chibi desktop companion, and customizable sprites. Built in Python with PySide6 / Qt.

[![Latest release](https://img.shields.io/github/v/release/chenyuda63-dotcom/Super-Kaoruko?color=dd91b2)](https://github.com/chenyuda63-dotcom/Super-Kaoruko/releases/latest)
[![Stars](https://img.shields.io/github/stars/chenyuda63-dotcom/Super-Kaoruko?style=social)](https://github.com/chenyuda63-dotcom/Super-Kaoruko/stargazers)
[![Windows](https://img.shields.io/badge/platform-Windows-7caccf)](https://github.com/chenyuda63-dotcom/Super-Kaoruko/releases/latest)
[![Code license](https://img.shields.io/badge/code-MIT-9bc2a5)](LICENSE)


[Download the Windows source release](https://github.com/chenyuda63-dotcom/Super-Kaoruko/releases/tag/v1.0.0) · [Original Berry Buddy example (v0.1.0)](https://github.com/chenyuda63-dotcom/Super-Kaoruko/releases/tag/v0.1.0)

![Latest Super-Kaoruko desktop pet; all usage data in the illustration is simulated](docs/kaoruko-demo.png)

## 功能特色

- 19 组动画，每组 24 帧：待机、挥手、摸头、敲头、陪学、吃蛋糕、四边探头等。
- 小碎步拖动，探头后安静停留，手动动作有限循环。
- 可选 Codex 五小时/每周蛋糕额度，草莓 Token 计数，5 分钟后台刷新。
- 专注计时（预设或自定义），陪伴写作业，每日互动计数。
- 角色大小、速度、位置保存，单实例防重启，缓存有上限。

## 快速安装

1. 下载 [v1.0.0 Windows 源码包](https://github.com/chenyuda63-dotcom/Super-Kaoruko/releases/download/v1.0.0/Super-Kaoruko-v1.0.0-Windows-source.zip) 并解压。
2. 安装 [64 位官方 Python 3.10+](https://www.python.org/downloads/windows/)。
3. 双击 `run.bat`，首次会创建项目虚拟环境并从 PyPI 安装依赖。

左键摸头，右键敲头，拖动移动，双击打开蛋糕额度看板，Shift+右键或中键打开动作和设置菜单。Codex 绑定默认关闭；如需读取真实额度，请选择在本机安装的官方 codex.exe，然后点刷新。

## English

A customizable Windows desktop companion, featuring the authorized dark-violet Kaoruko character edition, a two-arc quota dashboard, focus sessions, 19 animation sets, stable edge peeking, persistent user preferences, and local interaction counts. Install official 64-bit Python, extract the release ZIP and double-click run.bat. Optional Codex quota access uses the official installed App Server API; settings are local, with no bundled credentials or telemetry.

## Privacy and licensing

Source code is MIT-licensed. Character artwork has separate terms: see [ARTWORK_NOTICE.md](ARTWORK_NOTICE.md); the uploader confirmed public-distribution permission. This is an unofficial fan project, not affiliated with the rights holders or OpenAI. No personal configuration, account credentials, real quota data, or private conversation records are included. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for Qt and Python. No Python/Qt runtime binaries are redistributed.

The earlier fully original Berry Buddy sample remains available in the [berry-buddy branch](https://github.com/chenyuda63-dotcom/Super-Kaoruko/tree/berry-buddy) and v0.1.0 release.
