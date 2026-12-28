"""Portable launcher: explicit UI if startup fails."""
from pathlib import Path
import sys, traceback
try:
    from main import main
    raise SystemExit(main())
except Exception:
    try:
        path=Path(__file__).with_name("launch-error.log")
        path.write_text(traceback.format_exc(),encoding="utf-8")
    except OSError:
        pass
    if sys.platform=="win32":
        import ctypes
        ctypes.windll.user32.MessageBoxW(None,"超级薰子未能启动。请双击 troubleshoot.bat 查看具体错误。","超级薰子 · 启动失败",0x10)
    else:raise
    raise SystemExit(1)
