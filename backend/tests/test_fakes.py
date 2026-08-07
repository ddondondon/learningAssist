"""Fake実装自体の仕様確認(FakeASR / FakeTranslator)。"""
import pytest

from app.asr.base import AudioSegment
from app.asr.fake import FakeASR
from app.translate.fake import FakeTranslator


def make_segment() -> AudioSegment:
    return AudioSegment(pcm16=b"\x00" * 3200, start=0.0, end=0.1)


async def test_fake_asr_returns_script_in_order() -> None:
    asr = FakeASR(script=["First.", "Second."])
    r1 = await asr.transcribe(make_segment())
    r2 = await asr.transcribe(make_segment())
    assert (r1.text, r1.language) == ("First.", "en")
    assert r2.text == "Second."


async def test_fake_asr_returns_default_after_script_exhausted() -> None:
    asr = FakeASR(script=["Only one."], default="fallback.")
    await asr.transcribe(make_segment())
    r = await asr.transcribe(make_segment())
    assert r.text == "fallback."


async def test_fake_asr_raises_scripted_exception() -> None:
    asr = FakeASR(script=[RuntimeError("asr broken")])
    with pytest.raises(RuntimeError):
        await asr.transcribe(make_segment())


async def test_fake_translator_prefixes_ja() -> None:
    tr = FakeTranslator()
    assert await tr.translate("Hello.") == "[JA]Hello."


async def test_fake_translator_counts_chars() -> None:
    tr = FakeTranslator()
    assert tr.chars_used == 0
    await tr.translate("abcde")  # 5文字
    await tr.translate("xyz")  # 3文字
    assert tr.chars_used == 8


async def test_fake_translator_fail_mode_raises() -> None:
    tr = FakeTranslator(fail=True)
    with pytest.raises(Exception):
        await tr.translate("Hello.")
