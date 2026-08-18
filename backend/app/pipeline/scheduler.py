"""タイマー抽象(文確定のタイマー駆動化用)。

チャンク到着に依存せず無音2秒で文確定するため、パイプラインは
Scheduler 経由でコールバックを予約する。テストでは擬似時計を注入し、
実時間sleepに依存しない(test-plan.md §2)。
"""
import asyncio
from collections.abc import Awaitable, Callable
from typing import Protocol

AsyncCallback = Callable[[], Awaitable[None]]


class CancelHandle(Protocol):
    def cancel(self) -> None: ...


class Scheduler(Protocol):
    def call_later(self, delay_s: float, callback: AsyncCallback) -> CancelHandle:
        """delay_s 秒後に callback を実行する予約を入れる。"""
        ...


class _AsyncioHandle:
    def __init__(self, handle: "asyncio.TimerHandle") -> None:
        self._handle = handle

    def cancel(self) -> None:
        self._handle.cancel()


class AsyncioScheduler:
    """本番実装: asyncioイベントループのタイマーを使う。"""

    def call_later(self, delay_s: float, callback: AsyncCallback) -> CancelHandle:
        loop = asyncio.get_running_loop()
        handle = loop.call_later(
            delay_s, lambda: asyncio.ensure_future(callback())
        )
        return _AsyncioHandle(handle)
