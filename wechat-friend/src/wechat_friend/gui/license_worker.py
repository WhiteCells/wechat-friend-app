"""后台授权复核线程：启动门禁与每次开始执行前共用。"""

from __future__ import annotations

import logging

from PySide6.QtCore import QThread, Signal

from ..licensing import (
    LicenseClient,
    LicenseError,
    machine_fingerprint,
    machine_name,
    os_info,
)

logger = logging.getLogger(__name__)


class LicenseCheckWorker(QThread):
    """向服务端重新执行状态查询、激活刷新和登录放行三步校验。"""

    succeeded = Signal(object)  # LicenseSession
    failed = Signal(str)

    def __init__(
        self,
        *,
        server_url: str,
        activation_code: str,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._server_url = server_url
        self._activation_code = activation_code
        self._machine_id = machine_fingerprint()
        self._client_name = machine_name()
        self._client_os = os_info()

    def run(self) -> None:
        try:
            session = LicenseClient(
                server_url=self._server_url,
                machine_id=self._machine_id,
                machine_name=self._client_name,
                os_name=self._client_os,
            ).authorize(self._activation_code)
        except LicenseError as error:
            self.failed.emit(str(error))
        except Exception as error:  # noqa: BLE001 - 保证授权界面不会卡死
            logger.exception("客户端授权校验异常")
            self.failed.emit(f"授权校验异常：{error}")
        else:
            self.succeeded.emit(session)
