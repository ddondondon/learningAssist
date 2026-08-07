"""VADセグメンタ。

Silero VADへの依存を切り離すため、フレームごとの発話確率を返す
SpeechDetector を注入する設計とする(ユニットテストではFakeを注入)。
タイムスタンプはサンプル数基準で計算し、浮動小数点誤差を避ける。
"""
import math
from dataclasses import dataclass
from typing import Protocol

from app.asr.base import AudioSegment

BYTES_PER_SAMPLE = 2  # PCM16


class SpeechDetector(Protocol):
    def __call__(self, frame: bytes) -> float:
        """1フレーム(frame_samples サンプルのPCM16)の発話確率 0.0〜1.0 を返す。"""
        ...


@dataclass
class SegmenterConfig:
    """VADパラメータ(CLAUDE.md/指示書の指定により設定値として外出し)。

    初期値は承認済み(2026-08-07)。統合テスト・システムテストで調整する前提。
    """

    sample_rate: int = 16000
    frame_samples: int = 512  # Silero VADの要求フレーム長(32ms @16kHz)
    speech_threshold: float = 0.5  # これ以上の確率を発話とみなす
    min_silence_ms: int = 500  # この長さの無音でセグメントを区切る
    max_segment_s: float = 9.0  # 最大セグメント長(8〜10sの中間値)
    min_segment_ms: int = 300  # 発話部分がこれ未満のセグメントは破棄


class VADSegmenter:
    """PCM16ストリームを発話セグメントに区切る。

    push() に任意長のチャンクを渡すと、確定したセグメントのリストを返す。
    flush() で未確定分を強制確定する(ストリーム終端用)。
    """

    def __init__(
        self, detector: SpeechDetector, config: SegmenterConfig | None = None
    ) -> None:
        self._detector = detector
        self._config = config or SegmenterConfig()
        c = self._config
        self._frame_bytes = c.frame_samples * BYTES_PER_SAMPLE
        self._silence_frames_to_split = math.ceil(
            (c.min_silence_ms / 1000) * c.sample_rate / c.frame_samples
        )
        self._max_segment_frames = math.ceil(
            c.max_segment_s * c.sample_rate / c.frame_samples
        )
        self._min_speech_samples = int((c.min_segment_ms / 1000) * c.sample_rate)

        # フレーム化前の端数バイトを保持(250msチャンク等、フレーム非整数倍の入力対応)
        self._partial = b""
        self._frame_index = 0  # ストリーム先頭からの通算フレーム数
        self._global_silence_frames = 0  # 現在継続中の無音フレーム数(セグメント外含む)

        self._segment_frames: list[bytes] = []  # 切り出し中セグメントのフレーム列
        self._segment_start_frame = 0
        self._trailing_silence = 0  # セグメント末尾に連続する無音フレーム数

    @property
    def silence_duration(self) -> float:
        """現在継続中の無音の長さ(秒)。文確定判定(無音2秒)に使う。"""
        return self._frames_to_seconds(self._global_silence_frames)

    def push(self, chunk: bytes) -> list[AudioSegment]:
        segments: list[AudioSegment] = []
        data = self._partial + chunk
        n_frames = len(data) // self._frame_bytes
        for i in range(n_frames):
            frame = data[i * self._frame_bytes : (i + 1) * self._frame_bytes]
            seg = self._process_frame(frame)
            if seg is not None:
                segments.append(seg)
        self._partial = data[n_frames * self._frame_bytes :]
        return segments

    def flush(self) -> list[AudioSegment]:
        """未確定セグメントを強制確定する(端数バイトは破棄)。"""
        self._partial = b""
        seg = self._close_segment()
        return [seg] if seg is not None else []

    def _process_frame(self, frame: bytes) -> AudioSegment | None:
        is_speech = self._detector(frame) >= self._config.speech_threshold
        self._global_silence_frames = 0 if is_speech else self._global_silence_frames + 1

        emitted: AudioSegment | None = None
        if not self._segment_frames:
            if is_speech:
                self._segment_start_frame = self._frame_index
                self._segment_frames.append(frame)
                self._trailing_silence = 0
        else:
            self._segment_frames.append(frame)
            self._trailing_silence = 0 if is_speech else self._trailing_silence + 1
            if self._trailing_silence >= self._silence_frames_to_split:
                emitted = self._close_segment()
            elif len(self._segment_frames) >= self._max_segment_frames:
                emitted = self._close_segment()

        self._frame_index += 1
        return emitted

    def _close_segment(self) -> AudioSegment | None:
        if not self._segment_frames:
            return None
        frames = self._segment_frames
        start_frame = self._segment_start_frame
        speech_frames = len(frames) - self._trailing_silence
        self._segment_frames = []
        self._trailing_silence = 0

        # 発話部分が短すぎるセグメントは破棄
        if speech_frames * self._config.frame_samples < self._min_speech_samples:
            return None

        start_sample = start_frame * self._config.frame_samples
        end_sample = (start_frame + len(frames)) * self._config.frame_samples
        return AudioSegment(
            pcm16=b"".join(frames),
            start=start_sample / self._config.sample_rate,
            end=end_sample / self._config.sample_rate,
        )

    def _frames_to_seconds(self, frames: int) -> float:
        return frames * self._config.frame_samples / self._config.sample_rate
