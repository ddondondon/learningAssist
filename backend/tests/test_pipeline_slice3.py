"""スライス③のパイプライン変更: タイマー駆動の文確定・翻訳の非同期化。

実時間sleepは使わず、注入した擬似スケジューラ(FakeScheduler)を進めて検証する。
"""
import asyncio

from app.asr.fake import FakeASR
from app.pipeline.pipeline import TranscriptionPipeline
from app.pipeline.scheduler import AsyncCallback
from app.pipeline.segmenter import SegmenterConfig, VADSegmenter
from app.translate.fake import FakeTranslator
from tests.test_pipeline import SILENCE_1S, SPEECH_1S, EventCollector
from tests.test_segmenter import fake_detector

WAIT_TIMEOUT = 2.0  # 実装がブロックした場合にテストを失敗させるための上限


class _Entry:
    def __init__(self, due: float, callback: AsyncCallback) -> None:
        self.due = due
        self.callback = callback
        self.canceled = False

    def cancel(self) -> None:
        self.canceled = True


class FakeScheduler:
    """擬似時計: advance()で時間を進め、期限が来たコールバックを実行する。"""

    def __init__(self) -> None:
        self.now = 0.0
        self._entries: list[_Entry] = []

    def call_later(self, delay_s: float, callback: AsyncCallback) -> _Entry:
        entry = _Entry(self.now + delay_s, callback)
        self._entries.append(entry)
        return entry

    async def advance(self, dt: float) -> None:
        self.now += dt
        due = [e for e in self._entries if not e.canceled and e.due <= self.now]
        self._entries = [e for e in self._entries if e not in due]
        for entry in due:
            await entry.callback()
        # コールバックが生成した翻訳タスク(create_task)を実行させる
        await asyncio.sleep(0)


def make_pipeline(
    asr: FakeASR, translator: FakeTranslator | object
) -> tuple[TranscriptionPipeline, EventCollector, FakeScheduler]:
    sink = EventCollector()
    scheduler = FakeScheduler()
    pipeline = TranscriptionPipeline(
        segmenter=VADSegmenter(fake_detector, SegmenterConfig()),
        asr=asr,
        translator=translator,  # type: ignore[arg-type]
        emit=sink,
        scheduler=scheduler,
    )
    return pipeline, sink, scheduler


async def test_timer_finalizes_pending_without_further_chunks() -> None:
    """チャンク送信が止まっても、無音2秒経過(擬似時計)で文が確定する。"""
    pipeline, sink, scheduler = make_pipeline(
        FakeASR(script=["no punctuation here"]), FakeTranslator()
    )
    await asyncio.wait_for(
        pipeline.process_chunk(SPEECH_1S + SILENCE_1S), timeout=WAIT_TIMEOUT
    )
    assert [t.state for t in sink.transcripts()] == ["interim"]  # まだ確定しない

    await asyncio.wait_for(scheduler.advance(2.0), timeout=WAIT_TIMEOUT)
    states = [t.state for t in sink.transcripts()]
    assert states == ["interim", "final"]
    assert sink.transcripts()[1].ja == "[JA]no punctuation here"


async def test_timer_does_not_double_finalize_after_arrival_rule() -> None:
    """次セグメント到着で確定済みのセグメントを、タイマーが二重確定しない。"""
    pipeline, sink, scheduler = make_pipeline(
        FakeASR(script=["first part", "second part."]), FakeTranslator()
    )
    await asyncio.wait_for(
        pipeline.process_chunk((SPEECH_1S + SILENCE_1S) * 2), timeout=WAIT_TIMEOUT
    )
    await asyncio.wait_for(pipeline.finish(), timeout=WAIT_TIMEOUT)
    await asyncio.wait_for(scheduler.advance(10.0), timeout=WAIT_TIMEOUT)

    finals = [t for t in sink.transcripts() if t.state == "final"]
    assert sorted(t.id for t in finals) == ["seg-1", "seg-2"]  # 各1回のみ


class GatedTranslator:
    """gateがセットされるまでtranslateが完了しないFake(遅い翻訳の再現)。"""

    def __init__(self) -> None:
        self.gate = asyncio.Event()
        self._chars = 0

    async def translate(
        self, text: str, source: str = "EN", target: str = "JA"
    ) -> str:
        await self.gate.wait()
        self._chars += len(text)
        return "[JA]" + text

    @property
    def chars_used(self) -> int:
        return self._chars


async def test_slow_translation_does_not_block_subsequent_interim() -> None:
    """翻訳待ちの間も後続セグメントのASR・interim発火が進む(非同期化)。"""
    translator = GatedTranslator()
    pipeline, sink, _ = make_pipeline(
        FakeASR(script=["First part.", "Second part."]), translator
    )
    # 翻訳がゲートで止まっていても、process_chunkは両セグメントのinterimを出し切る
    await asyncio.wait_for(
        pipeline.process_chunk((SPEECH_1S + SILENCE_1S) * 2), timeout=WAIT_TIMEOUT
    )
    interims = [t.id for t in sink.transcripts() if t.state == "interim"]
    assert interims == ["seg-1", "seg-2"]
    assert [t for t in sink.transcripts() if t.state == "final"] == []

    # ゲートを開けるとfinish()で翻訳完了まで待ち、finalが出揃う
    translator.gate.set()
    await asyncio.wait_for(pipeline.finish(), timeout=WAIT_TIMEOUT)
    finals = {t.id for t in sink.transcripts() if t.state == "final"}
    assert finals == {"seg-1", "seg-2"}
