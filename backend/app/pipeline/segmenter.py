"""VADセグメンタ(スタブ — 手順5で実装)。

Silero VADへの依存を切り離すため、フレームごとの発話確率を返す
SpeechDetector を注入する設計とする(ユニットテストではFakeを注入)。
"""
from dataclasses import dataclass
from typing import Protocol

from app.asr.base import AudioSegment


class SpeechDetector(Protocol):
    def __call__(self, frame: bytes) -> float:
        """1フレーム(frame_samples サンプルのPCM16)の発話確率 0.0〜1.0 を返す。"""
        ...


@dataclass
class SegmenterConfig:
    """VADパラメータ(CLAUDE.md/指示書の指定により設定値として外出し)。"""

    sample_rate: int = 16000
    frame_samples: int = 512  # Silero VADの要求フレーム長(32ms @16kHz)
    speech_threshold: float = 0.5  # これ以上の確率を発話とみなす
    min_silence_ms: int = 500  # この長さの無音でセグメントを区切る
    max_segment_s: float = 9.0  # 最大セグメント長(8〜10sの中間値)
    min_segment_ms: int = 300  # これ未満のセグメントは破棄


class VADSegmenter:
    """PCM16ストリームを発話セグメントに区切る。

    push() に任意長のチャンクを渡すと、確定したセグメントのリストを返す。
    flush() で未確定分を強制確定する(ストリーム終端用)。
    """

    def __init__(self, detector: SpeechDetector, config: SegmenterConfig | None = None) -> None:
        raise NotImplementedError

    def push(self, chunk: bytes) -> list[AudioSegment]:
        raise NotImplementedError

    def flush(self) -> list[AudioSegment]:
        raise NotImplementedError

    @property
    def silence_duration(self) -> float:
        """現在継続中の無音の長さ(秒)。文確定判定(無音2秒)に使う。"""
        raise NotImplementedError
