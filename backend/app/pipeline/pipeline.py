"""文字起こしパイプライン。

音声チャンク → リングバッファ → VADSegmenter → ASREngine → 文確定判定
→ Translator → イベントpush。
ASR・翻訳は抽象IF(ASREngine / Translator)のみに依存する。
"""
import logging
import time
from collections.abc import Awaitable, Callable

from app.asr.base import ASREngine, AudioSegment
from app.pipeline.finalize import SentenceFinalizer
from app.pipeline.ring_buffer import RingBuffer
from app.pipeline.scheduler import Scheduler
from app.pipeline.segmenter import VADSegmenter
from app.translate.base import Translator
from app.ws.messages import ErrorEvent, ServerEvent, TranscriptEvent

logger = logging.getLogger(__name__)

EventSink = Callable[[ServerEvent], Awaitable[None]]

# 受信バッファ容量: 60秒分のPCM16(異常時に無制限にメモリを食わないための上限)
INGRESS_BUFFER_SECONDS = 60
SAMPLE_RATE = 16000
BYTES_PER_SECOND = SAMPLE_RATE * 2


class TranscriptionPipeline:
    """状態遷移(interfaces.md §3)に従いイベントを発火する。

    - セグメント切り出し → ASR → `transcript(interim, ja=null)`
    - 文確定 → 翻訳成功 → `transcript(final, ja=訳文)`
    - 翻訳失敗 → `transcript(final, ja=null)` + `error(translate_failed)`
    - ASR失敗 → セグメント破棄 + `error(asr_failed, recoverable=true)`
    """

    def __init__(
        self,
        segmenter: VADSegmenter,
        asr: ASREngine,
        translator: Translator,
        emit: EventSink,
        scheduler: "Scheduler | None" = None,  # 無音2秒のタイマー駆動確定用(スライス③)
    ) -> None:
        self._scheduler = scheduler
        self._segmenter = segmenter
        self._asr = asr
        self._translator = translator
        self._emit = emit
        self._finalizer = SentenceFinalizer()
        self._ingress = RingBuffer(capacity=INGRESS_BUFFER_SECONDS * BYTES_PER_SECOND)
        self._seq = 0
        self._interim_by_id: dict[str, TranscriptEvent] = {}  # final待ちのinterim

    async def process_chunk(self, data: bytes) -> None:
        """音声チャンクを投入し、発生したイベントを emit に流す。"""
        self._ingress.append(data)
        buffered = self._ingress.pop(len(self._ingress))
        for segment in self._segmenter.push(buffered):
            await self._handle_segment(segment)
        # 無音2秒ルールによる確定
        for seg_id in self._finalizer.on_silence(self._segmenter.silence_duration):
            await self._finalize(seg_id)

    async def finish(self) -> None:
        """ストリーム終端。未確定セグメントを flush して確定まで進める。"""
        for segment in self._segmenter.flush():
            await self._handle_segment(segment)
        for seg_id in list(self._interim_by_id):
            await self._finalize(seg_id)

    async def _handle_segment(self, segment: AudioSegment) -> None:
        elapsed_start = time.perf_counter()
        try:
            result = await self._asr.transcribe(segment)
        except Exception as exc:  # ASR失敗 → セグメント破棄
            logger.warning("ASR failed for segment %.1f-%.1fs: %s", segment.start, segment.end, exc)
            await self._emit(
                ErrorEvent(code="asr_failed", message=str(exc), recoverable=True)
            )
            return
        elapsed = time.perf_counter() - elapsed_start
        audio_seconds = segment.end - segment.start
        # 処理速度(実時間比)。システムテストの熱検証に使う(指示書§4)
        logger.info(
            "ASR segment %.1f-%.1fs: %.2fs audio in %.2fs (x%.1f realtime)",
            segment.start,
            segment.end,
            audio_seconds,
            elapsed,
            audio_seconds / elapsed if elapsed > 0 else float("inf"),
        )

        self._seq += 1
        seg_id = f"seg-{self._seq}"
        interim = TranscriptEvent(
            id=seg_id,
            state="interim",
            en=result.text,
            ja=None,
            start=segment.start,
            end=segment.end,
        )
        self._interim_by_id[seg_id] = interim
        await self._emit(interim)
        for finalize_id in self._finalizer.add(seg_id, result.text):
            await self._finalize(finalize_id)

    async def _finalize(self, seg_id: str) -> None:
        interim = self._interim_by_id.pop(seg_id, None)
        if interim is None:
            return
        ja: str | None
        error: ErrorEvent | None = None
        try:
            ja = await self._translator.translate(interim.en)
        except Exception as exc:  # 翻訳失敗 → final(ja=null) + error
            logger.warning("translation failed for %s: %s", seg_id, exc)
            ja = None
            error = ErrorEvent(
                code="translate_failed", message=str(exc), recoverable=True
            )
        await self._emit(
            TranscriptEvent(
                id=seg_id,
                state="final",
                en=interim.en,
                ja=ja,
                start=interim.start,
                end=interim.end,
            )
        )
        if error is not None:
            await self._emit(error)
