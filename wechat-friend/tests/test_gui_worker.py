"""GUI 后台任务的基础测试（不依赖真实桌面）。"""

from __future__ import annotations

from wechat_friend.flow import RunOptions
from wechat_friend.gui.worker import FlowWorker, TopmostWorker


class _NoWindows:
    def discover(self):
        return []


def test_topmost_worker_reports_missing_wechat(monkeypatch) -> None:
    import wechat_friend.gui.worker as worker_module

    monkeypatch.setattr(worker_module, "WindowService", lambda: _NoWindows())
    results: list[tuple[bool, object, str]] = []
    worker = TopmostWorker()
    worker.done.connect(lambda ok, windows, message: results.append((ok, windows, message)))

    worker.run()

    assert results
    ok, windows, message = results[0]
    assert ok is False
    assert windows == []
    assert "未检测到微信窗口" in message


def _fake_clock(monkeypatch, minutes: int):
    """把 FlowWorker 里的 time 换成"每次 sleep 前进 1 秒"的假时钟。"""
    import wechat_friend.gui.worker as worker_module

    clock = {"now": 0.0}

    def fake_monotonic() -> float:
        return clock["now"]

    def fake_sleep(seconds: float) -> None:
        clock["now"] += max(seconds, 1.0)

    monkeypatch.setattr(worker_module, "pick_interval_minutes", lambda *_args, **_kwargs: minutes)
    monkeypatch.setattr(worker_module.time, "monotonic", fake_monotonic)
    monkeypatch.setattr(worker_module.time, "sleep", fake_sleep)
    return clock


def test_flow_worker_interval_wait_emits_countdown(monkeypatch) -> None:
    _fake_clock(monkeypatch, 1)
    events = []
    worker = FlowWorker(["13800138000"], RunOptions(interval_min=1, interval_max=1))
    worker.event.connect(events.append)

    worker._wait_between("13900139000")

    assert events, "等待期间应当有倒计时事件"
    assert any("等待中" in event.message for event in events)
    assert events[-1].message == "间隔结束，继续下一个号码"
    assert events[-1].phone == "13900139000"


def test_flow_worker_interval_can_be_cancelled(monkeypatch) -> None:
    _fake_clock(monkeypatch, 2)
    events = []
    worker = FlowWorker(["13800138000"], RunOptions(interval_min=2, interval_max=2))
    worker.event.connect(events.append)
    worker.cancel()

    worker._wait_between("13900139000")

    assert events == []


def test_flow_worker_skips_wait_when_interval_is_zero(monkeypatch) -> None:
    _fake_clock(monkeypatch, 0)
    events = []
    worker = FlowWorker(["13800138000"], RunOptions())
    worker.event.connect(events.append)

    worker._wait_between("13900139000")

    assert events == []
