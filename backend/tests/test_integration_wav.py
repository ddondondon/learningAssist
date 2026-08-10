"""統合テスト: 既知WAV → 実VAD(Silero)+ 実ASR(mlx-whisper)→ 字幕イベント。

ローカル(macOS)専用。CIでは `-m integration` マーカーで除外される。
合否基準は緩いアサーションのみ(test-plan.md §3。ASR出力の完全一致は求めない)。

重量級依存(mlx_whisper / torch)はテスト関数内で遅延importし、
collection時にsys.modulesを汚さないこと(tests/test_no_heavy_imports.py との両立)。
"""
import logging
import wave
from pathlib import Path

import pytest

pytestmark = pytest.mark.integration

FIXTURE = Path(__file__).parent / "fixtures" / "news.wav"
EXPECTED_KEYWORDS = ("museum", "illusion", "optical", "miami")
CHUNK_BYTES = 8000  # 250ms相当(実時間ペーシングはsend_wav.pyで行うためここでは省略)


@pytest.fixture()
def wav_pcm() -> bytes:
    if not FIXTURE.exists():
        pytest.skip(f"WAVフィクスチャ未配置: {FIXTURE}")
    with wave.open(str(FIXTURE), "rb") as wf:
        assert (wf.getframerate(), wf.getnchannels(), wf.getsampwidth()) == (16000, 1, 2)
        return wf.readframes(wf.getnframes())


async def test_wav_produces_expected_transcript_events(
    wav_pcm: bytes, caplog: pytest.LogCaptureFixture
) -> None:
    pytest.importorskip("mlx_whisper")
    pytest.importorskip("silero_vad")
    from app.asr.mlx_whisper_asr import MlxWhisperASR
    from app.pipeline.pipeline import TranscriptionPipeline
    from app.pipeline.segmenter import SegmenterConfig, VADSegmenter
    from app.pipeline.silero import SileroSpeechDetector
    from app.translate.fake import FakeTranslator
    from tests.test_pipeline import EventCollector

    caplog.set_level(logging.INFO, logger="app.pipeline.pipeline")

    sink = EventCollector()
    pipeline = TranscriptionPipeline(
        segmenter=VADSegmenter(SileroSpeechDetector(), SegmenterConfig()),
        asr=MlxWhisperASR(model_name="small"),
        translator=FakeTranslator(),
        emit=sink,
    )
    for offset in range(0, len(wav_pcm), CHUNK_BYTES):
        await pipeline.process_chunk(wav_pcm[offset : offset + CHUNK_BYTES])
    await pipeline.finish()

    transcripts = sink.transcripts()
    assert transcripts, "transcriptイベントが1件も発火しなかった"

    # 期待キーワードが(大文字小文字無視で)含まれる
    all_text = " ".join(t.en for t in transcripts).lower()
    for keyword in EXPECTED_KEYWORDS:
        assert keyword in all_text, f"キーワード {keyword!r} が含まれない: {all_text}"

    # finalイベントが1件以上
    finals = [t for t in transcripts if t.state == "final"]
    assert len(finals) >= 1

    # start/endの単調増加(セグメント間は非重複、各セグメントはstart<end)
    interims = [t for t in transcripts if t.state == "interim"]
    for t in transcripts:
        assert t.start < t.end
    for prev, cur in zip(interims, interims[1:]):
        assert prev.end <= cur.start

    # 処理速度(実時間比)ログを表示(レポート用。-s 付きで実行)
    print()
    for record in caplog.records:
        message = record.getMessage()
        if "realtime" in message:
            print(message)
    print(f"segments={len(interims)} finals={len(finals)}")
    print("---- 認識テキスト(final) ----")
    for t in finals:
        print(f"[{t.start:6.2f}-{t.end:6.2f}] {t.en}")
