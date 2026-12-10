"""PyInstaller 运行时钩子：加固 Windows 冻结产物的 stdio 编码。

背景
----
PyInstaller 6.x 的 Windows 启动器用 isolated PyConfig 初始化解释器，
PYTHONUTF8 / PYTHONIOENCODING 这类环境变量不会被采用。当产物被重定向（文件/管道）
运行时，sys.stdout 走系统 ANSI 代码页（英文系统为 cp1252），
main.py 启动路径里的 print(f"主题已切换为: ...") 会抛 UnicodeEncodeError；
未捕获后主线程退出，而非守护线程还会让进程“看起来仍然活着”。

处理
----
只调整冻结进程 stdio 的编码/错误处理，不触碰任何业务逻辑：
  1. 尽量把编码设成 utf-8（日志可读、中文可打印）；
  2. 失败则退化为 errors="replace"，绝不因为打印中文而让进程崩溃。
非 Windows 平台不做任何修改（POSIX 上 stdio 本来就是 UTF-8）。
"""

import sys


def _harden(stream) -> None:
    if stream is None:
        return
    for kwargs in ({"encoding": "utf-8", "errors": "replace"}, {"errors": "replace"}):
        try:
            stream.reconfigure(**kwargs)
            return
        except Exception:
            continue


if sys.platform == "win32":
    for _name in ("stdout", "stderr"):
        _harden(getattr(sys, _name, None))
