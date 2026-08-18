"""ASRウォームアップ。

サーバー起動時にダミー音声(無音1秒)で1回 transcribe を実行し、
モデルのロード・コンパイルを済ませる(初回セグメントの遅延解消)。
失敗しても起動は継続する(ログのみ)。
"""
import logging
import time

from app.asr.base import ASREngine, AudioSegment

logger = logging.getLogger(__name__)

WARMUP_SECONDS = 1.0
SAMPLE_RATE = 16000


async def warmup_asr(asr: ASREngine) -> None:
    pcm16 = b"\x00" * int(SAMPLE_RATE * 2 * WARMUP_SECONDS)
    segment = AudioSegment(pcm16=pcm16, start=0.0, end=WARMUP_SECONDS)
    started = time.perf_counter()
    try:
        await asr.transcribe(segment)
    except Exception as exc:
        logger.warning("ASR warmup failed (server continues): %s", exc)
        return
    logger.info("ASR warmup completed in %.1fs", time.perf_counter() - started)
