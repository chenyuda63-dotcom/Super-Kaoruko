<img src="assets/berry-buddy.png" width="128" alt="Original Berry Buddy mascot">

# Super-Kaoruko / Berry Buddy · 莓莓桌宠

![Original demo preview; all quota numbers are mock data](docs/preview.png)

**v0.1.0** — 一个轻量的 Windows 桌面陪伴应用，含原创草莓精灵示例。源代码公开，示例素材由本项目的程序绘制；不包含其他动漫角色或私人桌宠素材。与 OpenAI、Qt 或任何动漫作品无官方关联。

## 快速开始

推荐 Windows 10/11、64 位、Python 3.10–3.15。从 [python.org](https://www.python.org/downloads/windows/) 安装官方 Python。进入项目目录，在 PowerShell 运行：

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --index-url https://pypi.org/simple -r requirements.txt
.\.venv\Scripts\python.exe launch.py
```

无需管理员权限，不自动安装系统服务或开机自启动。依赖来自官方 PyPI；本仓库不包含 Python、Qt 二进制文件。右键系统托盘图标或 Shift+右键桌宠可退出。

## 功能与操作

- 左键摸头，右键轻敲；拖拽会随方向播放步行动画，拖到屏幕四边会探头。
- 双击打开蛋糕额度看板；中键、Shift+右键或系统托盘打开动作/设置菜单。
- 手动动作最多循环三次；待机、专注学习、自动学习、睡眠逻辑独立。
- 支持 15/25/45/60 分钟及自定义专注计时、暂停、继续、取消；每日记录摸头/敲头次数。
- 可选 Codex 额度看板：五小时/每周剩余进度与每日 Token；每日 Token 不等于每日额度上限。未知数据不会显示为零或猜测值。

## 可选 Codex 额度

默认未绑定，也不自动查询。使用看板“更多设置”选择已安装并信任的官方 `codex.exe`，然后刷新。通过官方 Codex App Server 的只读 `account/rateLimits/read`、`account/usage/read` 请求获取可用数据，不直接读取认证文件、访问令牌或私人聊天记录。你可以手动启用每五分钟自动刷新，也可以关闭。旧版 CLI、未登录或账号不支持时会显示未知/失败；支持手动输入和 JSON 导入（见 `quota-example.json`）。不消耗模型推理额度来估算数据。

个人设置、额度快照和互动次数保存在当前用户应用数据目录的 BerryBuddyDesktop 子目录，与其他桌宠分离，不会随仓库发布。删除本项目代码不会自动删除这些本地记录；需要时可以手动删除对应目录。没有第三方遥测上传。

## 自定义素材

`assets/` 包含 19 个动作文件夹，每个 24 张 384×416 的透明 PNG，按 `00.png` 到 `23.png` 命名。请保持透明背景、相同画布与身体尺寸；四边探头的可见主体应触及对应画布边缘。时间和状态映射见 `assets_manifest.py`。另有 11 档蛋糕进度图 `cake-gauge/00.png`–`10.png`、`strawberry-token.png` 及方形图标。可直接修改原创矢量绘制程序并重新生成：

```powershell
.\.venv\Scripts\python.exe generate_assets.py
```

请仅导入你拥有版权或明确获授权的素材；不要提交私人配置、账号数据、认证文件或未经授权的第三方作品。MIT 许可仅覆盖本仓库原创代码和原创示例素材，不为用户导入的作品授予额外权利。

## 测试

```powershell
.\.venv\Scripts\python.exe -m unittest -v test_desktop.py
$env:QT_QPA_PLATFORM = "offscreen"
.\.venv\Scripts\python.exe gui_smoke.py
```

发布验证使用 Windows 本机 Python/Qt，模拟交互、额度请求禁用。没有测试真实账号，具体额度取决于官方接口。

## English

Berry Buddy is an independent Windows desktop companion with a procedurally drawn original strawberry mascot. Install official Python and the PySide6 Essentials dependency via the commands above, then run `launch.py`. Left click pats, right click taps, drag moves with animation, double click opens the optional quota/focus dashboard; middle click, Shift+right click or the tray opens settings. Manual gestures are bounded; focus sessions are independent. Quota refresh is opt-in and uses the official installed Codex App Server only; unknown values are never fabricated. No account credentials or private mascot assets are distributed. Code and original example art are MIT licensed; see LICENSE and THIRD_PARTY_NOTICES.md.


### One-click Windows launcher
Double-click `run.bat` after installing official 64-bit Python. It creates an isolated project venv and installs the dependency from PyPI only if needed. The public demo uses the original Berry Buddy assets, and is separate from any private mascot installation.
