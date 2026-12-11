"""wechat-friend：微信好友自动化工具。"""

from __future__ import annotations

__version__ = "0.1.0"


def main(argv: list[str] | None = None) -> int:
    """GUI 入口（对应 wechat-friend 命令）。"""
    from .gui.app import run

    return run(argv)


__all__ = ["__version__", "main"]
