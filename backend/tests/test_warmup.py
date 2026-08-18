"""ASRウォームアップ: 起動時に1回transcribeが呼ばれること(FakeASRで検証)。"""
from app.asr.base import ASRResult, AudioSegment
from app.asr.warmup import warmup_asr


class SpyASR:
    def __init__(self, fail: bool = False) -> None:
        self.calls: list[AudioSegment] = []
        self._fail = fail

    async def transcribe(self, segment: AudioSegment) -> ASRResult:
        self.calls.append(segment)
        if self._fail:
            raise RuntimeError("model load failed")
        return ASRResult(text="", language="en")


async def test_warmup_calls_transcribe_once_with_silent_audio() -> None:
    spy = SpyASR()
    await warmup_asr(spy)
    assert len(spy.calls) == 1
    segment = spy.calls[0]
    assert len(segment.pcm16) >= 16000 * 2  # 1秒以上の無音PCM16
    assert segment.pcm16 == b"\x00" * len(segment.pcm16)


async def test_warmup_swallows_asr_errors() -> None:
    # ウォームアップ失敗でサーバー起動を止めない(ログのみ)
    spy = SpyASR(fail=True)
    await warmup_asr(spy)  # 例外が伝播しないこと
    assert len(spy.calls) == 1
