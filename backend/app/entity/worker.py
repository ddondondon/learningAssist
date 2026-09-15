"""エンティティワーカー。

finalテキストをバッファし、一定量(音声秒数または文字数)ごとに非同期で
抽出 → 重複排除 → 情報取得 → entityイベント発行を行う。
字幕パイプラインをブロックしない(add_finalは即座に戻る)。
"""
import asyncio
import logging
import re
from collections.abc import Awaitable, Callable

from app.entity.base import EntityExtractor, EntityInfoProvider
from app.ws.messages import EntityEvent, ErrorEvent, ServerEvent, SourceRef

logger = logging.getLogger(__name__)

EventSink = Callable[[ServerEvent], Awaitable[None]]

DEFAULT_BUFFER_SECONDS = 30.0
DEFAULT_BUFFER_CHARS = 600

_Batch = list[tuple[str, float, float]]  # (text, start, end)


def normalize_name(name: str) -> str:
    """重複排除用の正規化キー(原語name基準。小文字化・空白正規化・末尾記号除去)。"""
    collapsed = re.sub(r"\s+", " ", name).strip().casefold()
    return collapsed.rstrip(".,!?:;")


class EntityWorker:
    """状態: テキストバッファ、既出集合(正規化した原語name)、連続失敗フラグ。

    - バッファが buffer_seconds(音声時間)または buffer_chars に達したら
      1バッチとして抽出タスクを起動(1バッチ=LLM1呼び出し。空では呼ばない)
    - 抽出失敗: バッチ破棄 + entity_failed(連続失敗は1回のみ通知。成功でリセット)
    - 情報取得失敗: 当該エンティティをスキップ + entity_failed(同上の抑制に従う)
    - flush(): 残バッファを処理し、実行中タスクの完了を待つ(stop時用)
    """

    def __init__(
        self,
        extractor: EntityExtractor,
        info_provider: EntityInfoProvider,
        emit: EventSink,
        buffer_seconds: float = DEFAULT_BUFFER_SECONDS,
        buffer_chars: int = DEFAULT_BUFFER_CHARS,
    ) -> None:
        self._extractor = extractor
        self._info_provider = info_provider
        self._emit = emit
        self._buffer_seconds = buffer_seconds
        self._buffer_chars = buffer_chars
        self._loop = asyncio.get_running_loop()
        self._buffer: _Batch = []
        self._known: dict[str, str] = {}  # 正規化キー -> 原語name
        self._seq = 0
        self._failure_notified = False  # 連続失敗の通知抑制フラグ
        self._tasks: set[asyncio.Task[None]] = set()

    def add_final(self, text: str, start: float, end: float) -> None:
        """final確定した英語テキストを投入する(非ブロッキング)。"""
        if not text.strip():
            return
        self._buffer.append((text, start, end))
        duration = end - self._buffer[0][1]
        total_chars = sum(len(t) for t, _, _ in self._buffer)
        if duration >= self._buffer_seconds or total_chars >= self._buffer_chars:
            batch, self._buffer = self._buffer, []
            try:
                running = asyncio.get_running_loop()
            except RuntimeError:
                running = None
            if running is self._loop:
                self._spawn(batch)  # ループスレッドからは即タスク化(flushとのレース防止)
            else:
                # ワーカースレッド外から呼ばれても安全なようループ経由でタスク化する
                self._loop.call_soon_threadsafe(self._spawn, batch)

    async def flush(self) -> None:
        """残バッファを処理し、実行中タスクの完了を待つ。"""
        if self._buffer:
            batch, self._buffer = self._buffer, []
            self._spawn(batch)
        while self._tasks:
            await asyncio.gather(*list(self._tasks), return_exceptions=True)

    def abort(self) -> None:
        """切断時の後始末: 実行中の抽出タスクを取り消す。"""
        for task in list(self._tasks):
            task.cancel()

    def _spawn(self, batch: _Batch) -> None:
        task = self._loop.create_task(self._process(batch))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _process(self, batch: _Batch) -> None:
        text = " ".join(t for t, _, _ in batch)
        first_start = batch[0][1]
        known_names = list(self._known.values())
        try:
            entities = await self._extractor.extract(text, known_names)
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # 抽出失敗 → バッチ破棄
            logger.warning("entity extraction failed (batch discarded): %s", exc)
            await self._notify_failure(f"extraction failed: {exc}")
            return
        self._failure_notified = False  # 成功で通知抑制をリセット

        for entity in entities:
            key = normalize_name(entity.name)
            if key in self._known:
                continue  # セッション内で1回のみ(原語nameの正規化キー)
            try:
                info = await self._info_provider.lookup(entity)
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # 情報取得失敗 → 当該エンティティをスキップ
                logger.warning("entity lookup failed (skipped): %s: %s", entity.name, exc)
                await self._notify_failure(f"lookup failed: {entity.name}")
                continue
            self._known[key] = entity.name
            self._seq += 1
            event = EntityEvent(
                id=f"ent-{self._seq}",
                name=entity.name,
                name_ja=entity.name_ja,
                kind=entity.kind,
                summary_ja=info.summary_ja,
                thumbnail_url=info.thumbnail_url,
                source=(
                    SourceRef(title=info.source_title or "Wikipedia", url=info.source_url)
                    if info.source_url is not None
                    else None
                ),
                first_mentioned_at=first_start,
            )
            await self._safe_emit(event)

    async def _notify_failure(self, message: str) -> None:
        if self._failure_notified:
            return  # 連続失敗は1回のみ通知
        self._failure_notified = True
        await self._safe_emit(
            ErrorEvent(code="entity_failed", message=message, recoverable=True)
        )

    async def _safe_emit(self, event: ServerEvent) -> None:
        try:
            await self._emit(event)
        except Exception as exc:  # 切断後の発火等でemit先が閉じている場合
            logger.debug("entity emit failed (connection closed?): %s", exc)
