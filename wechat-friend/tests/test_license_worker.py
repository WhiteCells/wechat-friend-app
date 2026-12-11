"""开始执行前授权复核线程的测试。"""

from __future__ import annotations

from wechat_friend.gui.license_worker import LicenseCheckWorker
from wechat_friend.licensing import LicenseError


def test_license_worker_emits_session(monkeypatch) -> None:
    import wechat_friend.gui.license_worker as worker_module

    calls: list[tuple[str, str]] = []

    class FakeClient:
        def __init__(self, *, server_url, machine_id, machine_name, os_name) -> None:
            calls.append((server_url, machine_id))

        def authorize(self, activation_code: str):
            assert activation_code == "LIC-TEST-0001"
            return object()

    monkeypatch.setattr(worker_module, "LicenseClient", FakeClient)
    results: list[object] = []
    failures: list[str] = []
    worker = LicenseCheckWorker(
        server_url="http://license.test/api/v1",
        activation_code="LIC-TEST-0001",
    )
    worker.succeeded.connect(results.append)
    worker.failed.connect(failures.append)

    worker.run()

    assert failures == []
    assert len(results) == 1
    assert calls and calls[0][0] == "http://license.test/api/v1"


def test_license_worker_emits_failure(monkeypatch) -> None:
    import wechat_friend.gui.license_worker as worker_module

    class FakeClient:
        def __init__(self, **_kwargs) -> None:
            pass

        def authorize(self, _activation_code: str):
            raise LicenseError("该设备已被管理员解绑", 403)

    monkeypatch.setattr(worker_module, "LicenseClient", FakeClient)
    results: list[object] = []
    failures: list[str] = []
    worker = LicenseCheckWorker(
        server_url="http://license.test/api/v1",
        activation_code="LIC-TEST-0001",
    )
    worker.succeeded.connect(results.append)
    worker.failed.connect(failures.append)

    worker.run()

    assert results == []
    assert failures == ["该设备已被管理员解绑"]
