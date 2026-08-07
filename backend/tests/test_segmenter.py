"""VADセグメント区切り: 無音分割・最大長強制分割・短セグメント破棄。

実VAD(Silero)は使わず、フレームの内容から発話確率を返すFakeDetectorを注入する。
"""
from app.pipeline.segmenter import SegmenterConfig, VADSegmenter

FRAME_SAMPLES = 512
FRAME_BYTES = FRAME_SAMPLES * 2  # PCM16
FRAME_SEC = FRAME_SAMPLES / 16000  # 0.032s

SPEECH_FRAME = b"\x01\x00" * FRAME_SAMPLES
SILENCE_FRAME = b"\x00" * FRAME_BYTES


def fake_detector(frame: bytes) -> float:
    """非ゼロバイトを含むフレームを発話とみなすFake。"""
    return 0.9 if any(frame) else 0.0


def make_segmenter(**overrides: object) -> VADSegmenter:
    config = SegmenterConfig(**overrides)  # type: ignore[arg-type]
    return VADSegmenter(fake_detector, config)


def test_split_at_silence() -> None:
    seg = make_segmenter()
    segments = seg.push(SPEECH_FRAME * 32)  # 約1.02秒の発話
    segments += seg.push(SILENCE_FRAME * 32)  # 約1.02秒の無音(> min_silence 500ms)
    assert len(segments) == 1
    s = segments[0]
    assert s.start < 0.1  # 発話はストリーム先頭から
    duration = s.end - s.start
    assert 0.9 <= duration <= 1.6  # 発話約1秒 + 許容誤差(無音の一部を含んでもよい)
    assert len(s.pcm16) == int((s.end - s.start) * 16000) * 2  # 時刻とデータ長の整合


def test_forced_split_at_max_segment_length() -> None:
    seg = make_segmenter(max_segment_s=9.0)
    segments = seg.push(SPEECH_FRAME * 320)  # 約10.24秒の連続発話
    segments += seg.flush()
    assert len(segments) >= 2  # 最大長で強制分割される
    first = segments[0]
    assert (first.end - first.start) <= 9.0 + FRAME_SEC


def test_too_short_segment_discarded() -> None:
    seg = make_segmenter(min_segment_ms=300)
    segments = seg.push(SPEECH_FRAME * 4)  # 約128ms(< 300ms)
    segments += seg.push(SILENCE_FRAME * 32)
    segments += seg.flush()
    assert segments == []


def test_timestamps_monotonic_across_segments() -> None:
    seg = make_segmenter()
    audio = (SPEECH_FRAME * 32 + SILENCE_FRAME * 32) * 3  # 発話→無音 ×3
    segments = seg.push(audio)
    segments += seg.flush()
    assert len(segments) == 3
    for prev, cur in zip(segments, segments[1:]):
        assert prev.end <= cur.start
    for s in segments:
        assert s.start < s.end


def test_push_accepts_arbitrary_chunk_sizes() -> None:
    """250msチャンク(8000バイト)などフレーム非整数倍の入力を受け付ける。"""
    seg = make_segmenter()
    audio = SPEECH_FRAME * 32 + SILENCE_FRAME * 32
    segments = []
    for i in range(0, len(audio), 8000):
        segments += seg.push(audio[i : i + 8000])
    segments += seg.flush()
    assert len(segments) == 1


def test_silence_duration_tracking() -> None:
    seg = make_segmenter()
    seg.push(SPEECH_FRAME * 32)
    assert seg.silence_duration < 0.1  # 発話直後
    seg.push(SILENCE_FRAME * 64)  # 約2.05秒の無音
    assert seg.silence_duration >= 2.0


def test_flush_emits_pending_speech() -> None:
    seg = make_segmenter()
    assert seg.push(SPEECH_FRAME * 32) == []  # 無音が来ていないので未確定
    segments = seg.flush()
    assert len(segments) == 1
