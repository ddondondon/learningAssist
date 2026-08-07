"""文字起こしパイプライン(スタブ — 手順5で実装)。

音声チャンク → VADSegmenter → ASREngine → 文確定判定 → Translator → イベントpush。
ASR・翻訳は抽象IF(ASREngine / Translator)のみに依存する。
"""
from collections.abc import Awaitable, Callable

from app.asr.base import ASREngine
from app.pipeline.segmenter import VADSegmenter
from app.translate.base import Translator
from app.ws.messages import ServerEvent

EventSink = Callable[[ServerEvent], Awaitable[None]]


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
    ) -> None:
        raise NotImplementedError

    async def process_chunk(self, data: bytes) -> None:
        """音声チャンクを投入し、発生したイベントを emit に流す。"""
        raise NotImplementedError

    async def finish(self) -> None:
        """ストリーム終端。未確定セグメントを flush して確定まで進める。"""
        raise NotImplementedError
