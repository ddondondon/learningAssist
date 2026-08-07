"""文確定判定: 文末記号/次セグメント到着/無音2秒の各ルール。"""
from app.pipeline.finalize import SentenceFinalizer


def test_finalize_on_sentence_end_period() -> None:
    f = SentenceFinalizer()
    assert f.add("seg-1", "The president spoke today.") == ["seg-1"]


def test_finalize_on_sentence_end_question_and_exclamation() -> None:
    f = SentenceFinalizer()
    assert f.add("seg-1", "Is this real?") == ["seg-1"]
    assert f.add("seg-2", "Breaking news!") == ["seg-2"]


def test_no_finalize_without_sentence_end() -> None:
    f = SentenceFinalizer()
    assert f.add("seg-1", "The president said") == []


def test_finalize_pending_on_next_segment_arrival() -> None:
    f = SentenceFinalizer()
    assert f.add("seg-1", "The president said") == []
    # 次セグメント到着 → seg-1 確定。seg-2 は文末記号ありで自身も確定
    assert f.add("seg-2", "that the economy is strong.") == ["seg-1", "seg-2"]


def test_finalize_pending_on_next_segment_without_period() -> None:
    f = SentenceFinalizer()
    assert f.add("seg-1", "First part") == []
    assert f.add("seg-2", "second part") == ["seg-1"]  # seg-2 は保留のまま
    assert f.add("seg-3", "third part.") == ["seg-2", "seg-3"]


def test_finalize_on_silence_timeout() -> None:
    f = SentenceFinalizer(silence_timeout_s=2.0)
    assert f.add("seg-1", "Trailing thought") == []
    assert f.on_silence(1.0) == []  # まだ2秒未満
    assert f.on_silence(2.0) == ["seg-1"]


def test_on_silence_without_pending_returns_empty() -> None:
    f = SentenceFinalizer()
    assert f.on_silence(5.0) == []


def test_finalized_segment_not_finalized_twice() -> None:
    f = SentenceFinalizer()
    assert f.add("seg-1", "Done.") == ["seg-1"]
    assert f.on_silence(3.0) == []  # seg-1 は確定済み。再確定しない
