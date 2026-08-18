"""タイマー抽象(文確定のタイマー駆動化用)。

チャンク到着に依存せず無音2秒で文確定するため、パイプラインは
Scheduler 経由でコールバックを予約する。テストでは擬似時計を注入し、
実時間sleepに依存しない(test-plan.md §2)。
"""
from collections.abc import Awaitable, Callable
from typing import Protocol

AsyncCallback = Callable[[], Awaitable[None]]


class CancelHandle(Protocol):
    def cancel(self) -> None: ...


class Scheduler(Protocol):
    def call_later(self, delay_s: float, callback: AsyncCallback) -> CancelHandle:
        """delay_s 秒後に callback を実行する予約を入れる。"""
        ...


class AsyncioScheduler:
    """本番実装: asyncioイベントループのタイマーを使う(スタブ — 手順4で実装)。"""

    def call_later(self, delay_s: float, callback: AsyncCallback) -> CancelHandle:
        raise NotImplementedError
