"""ASR抽象インターフェース(interfaces.md §2)。

パイプラインはこのIFのみに依存する。具象実装(mlx-whisper等)を直接importしない。
"""
from dataclasses import dataclass
from typing import Protocol


@dataclass
class AudioSegment:
    pcm16: bytes  # 16kHz mono PCM16
    start: float  # セッション開始からの秒
    end: float


@dataclass
class ASRResult:
    text: str
    language: str  # "en" 想定


class ASREngine(Protocol):
    async def transcribe(self, segment: AudioSegment) -> ASRResult:
        """キュー投入型: 内部で直列処理し、順に結果を返す。
        将来のワーカー多重化はこのIFの裏側で行う。"""
        ...
