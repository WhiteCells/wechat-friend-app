"""PyInstaller 打包入口：等价于 ``python -m wechat_friend``。"""

from __future__ import annotations

import sys

from wechat_friend import main

if __name__ == "__main__":
    sys.exit(main())
