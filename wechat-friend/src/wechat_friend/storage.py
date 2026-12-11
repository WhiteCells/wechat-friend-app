"""按时间戳创建唯一目录（截图、上传归档共用）。"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path


def timestamped_directory(
    root: Path,
    moment: datetime | None = None,
    *,
    suffix: str = "",
) -> Path:
    """在 ``root`` 下创建 ``YYYY_MM_DD_HH_MM_SS<suffix>`` 目录，重名自动追加序号。

    多张图片并行识别时会同时归档，因此靠 ``mkdir`` 的原子性抢占目录名，
    而不是先 ``exists()`` 再创建（那样两个线程可能选到同一个名字）。
    """
    moment = moment or datetime.now()
    root.mkdir(parents=True, exist_ok=True)
    base = f"{moment.strftime('%Y_%m_%d_%H_%M_%S')}{suffix}"
    serial = 1
    while True:
        name = base if serial == 1 else f"{base}_{serial}"
        try:
            (root / name).mkdir()
        except FileExistsError:
            serial += 1
            continue
        return root / name
