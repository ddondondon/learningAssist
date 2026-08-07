"""パイプライン結合(FakeASR + FakeTranslator): チャンク投入 → interim → final。

状態遷移表(interfaces.md §3)のとおりにイベントが発火することを検証する。
"""
from app.asr.fake import FakeASR
from app.pipeline.pipeline import TranscriptionPipeline
from app.pipeline.segmenter import SegmenterConfig, VADSegmenter
from app.translate.fake import FakeTranslator
from app.ws.messages import ErrorEvent, ServerEvent, TranscriptEvent
from tests.test_segmenter import SILENCE_FRAME, SPEECH_FRAME, fake_detector


class EventCollector:
    def __init__(self) -> None:
        self.events: list[ServerEvent] = []

    async def __call__(self, event: ServerEvent) -> None:
        self.events.append(event)

    def transcripts(self) -> list[TranscriptEvent]:
        return [e for e in self.events if isinstance(e, TranscriptEvent)]

    def errors(self) -> list[ErrorEvent]:
        return [e for e in self.events if isinstance(e, ErrorEvent)]


def make_pipeline(
    asr: FakeASR, translator: FakeTranslator
) -> tuple[TranscriptionPipeline, EventCollector]:
    sink = EventCollector()
    segmenter = VADSegmenter(fake_detector, SegmenterConfig())
    return TranscriptionPipeline(segmenter, asr, translator, sink), sink


SPEECH_1S = SPEECH_FRAME * 32
SILENCE_1S = SILENCE_FRAME * 32


async def test_single_segment_interim_then_final() -> None:
    pipeline, sink = make_pipeline(
        FakeASR(script=["The economy is strong."]), FakeTranslator()
    )
    await pipeline.process_chunk(SPEECH_1S + SILENCE_1S)
    await pipeline.finish()

    ts = sink.transcripts()
    assert [t.state for t in ts] == ["interim", "final"]
    interim, final = ts
    assert interim.id == final.id == "seg-1"
    assert interim.en == "The economy is strong."
    assert interim.ja is None
    assert final.ja == "[JA]The economy is strong."
    assert final.start == interim.start and final.end == interim.end
    assert sink.errors() == []


async def test_two_segments_pending_finalized_by_next_arrival() -> None:
    pipeline, sink = make_pipeline(
        FakeASR(script=["The president said", "that inflation is falling."]),
        FakeTranslator(),
    )
    audio = (SPEECH_1S + SILENCE_1S) * 2
    await pipeline.process_chunk(audio)
    await pipeline.finish()

    ts = sink.transcripts()
    states = [(t.id, t.state) for t in ts]
    # seg-1 interim → (seg-2到着 or 無音2秒で) seg-1 final → seg-2 interim → seg-2 final
    assert ("seg-1", "interim") in states
    assert ("seg-1", "final") in states
    assert ("seg-2", "interim") in states
    assert ("seg-2", "final") in states
    assert states.index(("seg-1", "interim")) < states.index(("seg-1", "final"))
    assert states.index(("seg-2", "interim")) < states.index(("seg-2", "final"))


async def test_finish_finalizes_pending_segment() -> None:
    # 文末記号なし・無音なしでストリームが終わっても、finish()で確定される
    pipeline, sink = make_pipeline(FakeASR(script=["unfinished thought"]), FakeTranslator())
    await pipeline.process_chunk(SPEECH_1S)
    await pipeline.finish()

    ts = sink.transcripts()
    assert [t.state for t in ts] == ["interim", "final"]
    assert ts[1].ja == "[JA]unfinished thought"


async def test_asr_failure_discards_segment_and_emits_error() -> None:
    pipeline, sink = make_pipeline(
        FakeASR(script=[RuntimeError("model crashed")]), FakeTranslator()
    )
    await pipeline.process_chunk(SPEECH_1S + SILENCE_1S)
    await pipeline.finish()

    assert sink.transcripts() == []  # セグメントは破棄
    errors = sink.errors()
    assert len(errors) == 1
    assert errors[0].code == "asr_failed"
    assert errors[0].recoverable is True


async def test_translate_failure_emits_final_null_ja_and_error() -> None:
    pipeline, sink = make_pipeline(
        FakeASR(script=["Hello there."]), FakeTranslator(fail=True)
    )
    await pipeline.process_chunk(SPEECH_1S + SILENCE_1S)
    await pipeline.finish()

    ts = sink.transcripts()
    assert [t.state for t in ts] == ["interim", "final"]
    assert ts[1].ja is None  # 翻訳失敗 → final だが ja=null
    errors = sink.errors()
    assert len(errors) == 1
    assert errors[0].code == "translate_failed"


async def test_segment_ids_are_sequential() -> None:
    pipeline, sink = make_pipeline(
        FakeASR(script=["One.", "Two.", "Three."]), FakeTranslator()
    )
    await pipeline.process_chunk((SPEECH_1S + SILENCE_1S) * 3)
    await pipeline.finish()

    interim_ids = [t.id for t in sink.transcripts() if t.state == "interim"]
    assert interim_ids == ["seg-1", "seg-2", "seg-3"]
