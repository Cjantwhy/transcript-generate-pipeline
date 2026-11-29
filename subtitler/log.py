"""日志里不得出现 API key 或 Authorization 头：第三方库（httpx 等）只放行 WARNING 以上，
自己写 DEBUG 时也只记录 key 的来源（环境变量名），不记录值。
"""

import logging
import sys
from datetime import datetime
from pathlib import Path

# 现在都在项目目录里 uv run；打包成 GUI 发布前要改到用户数据目录
LOG_DIR = Path(__file__).resolve().parent.parent / "logs"
KEEP_RUNS = 20


class ConsoleFormatter(logging.Formatter):
    """故意不输出 exc_info：traceback 只进日志文件，控制台和 GUI 日志框始终一行。"""

    def format(self, record: logging.LogRecord) -> str:
        message = record.getMessage()
        if record.levelno >= logging.WARNING:
            return f"{record.levelname}: {message}"
        return message


def setup_logging() -> Path:
    """返回本次运行的日志文件路径。GUI 可以在此之后再给 root logger 挂自己的 handler。"""
    LOG_DIR.mkdir(exist_ok=True)
    _prune(KEEP_RUNS - 1)
    path = LOG_DIR / f"{datetime.now():%Y%m%d-%H%M%S}.log"

    # 不指定 encoding 时 Windows 会用 GBK
    file = logging.FileHandler(path, encoding="utf-8")
    file.setLevel(logging.DEBUG)
    file.setFormatter(
        logging.Formatter(
            "%(asctime)s %(levelname)s %(name)s: %(message)s", "%Y-%m-%d %H:%M:%S"
        )
    )

    root = logging.getLogger()
    root.setLevel(logging.WARNING)
    root.addHandler(file)
    # pythonw 启动时没有控制台，sys.stderr 是 None
    if sys.stderr is not None:
        console = logging.StreamHandler()
        console.setLevel(logging.INFO)
        console.setFormatter(ConsoleFormatter())
        root.addHandler(console)
    logging.getLogger("subtitler").setLevel(logging.DEBUG)
    return path


def _prune(keep: int) -> None:
    # 文件名是时间戳，按名字排序即按时间排序
    logs = sorted(LOG_DIR.glob("*.log"))
    for p in logs[: max(0, len(logs) - keep)]:
        try:
            p.unlink()
        except OSError:  # 另一个实例还开着这个文件
            pass
