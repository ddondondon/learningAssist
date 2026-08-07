"""WebSocketメッセージスキーマのバリデーション(正常系・異常系)。"""
import pytest
from pydantic import ValidationError

from app.ws.messages import (
    EntityEvent,
    ErrorEvent,
    StartMessage,
    StopMessage,
    TranscriptEvent,
    parse_control_message,
)

# --- 制御メッセージ(上り) ---


def test_parse_start_message() -> None:
    msg = parse_control_message(
        '{"type": "start", "sample_rate": 16000, "channels": 1, "format": "pcm16"}'
    )
    assert isinstance(msg, StartMessage)
    assert msg.sample_rate == 16000


def test_parse_stop_message() -> None:
    msg = parse_control_message('{"type": "stop"}')
    assert isinstance(msg, StopMessage)


def test_start_message_rejects_wrong_sample_rate() -> None:
    with pytest.raises(ValidationError):
        parse_control_message(
            '{"type": "start", "sample_rate": 44100, "channels": 1, "format": "pcm16"}'
        )


def test_start_message_rejects_stereo() -> None:
    with pytest.raises(ValidationError):
        parse_control_message(
            '{"type": "start", "sample_rate": 16000, "channels": 2, "format": "pcm16"}'
        )


def test_unknown_message_type_rejected() -> None:
    with pytest.raises(ValidationError):
        parse_control_message('{"type": "pause"}')


def test_broken_json_rejected() -> None:
    with pytest.raises(ValidationError):
        parse_control_message("not-json")


# --- transcript イベント(下り) ---


def test_transcript_interim_valid() -> None:
    ev = TranscriptEvent(id="seg-1", state="interim", en="Hello", ja=None, start=0.0, end=1.2)
    assert ev.type == "transcript"
    assert ev.ja is None


def test_transcript_final_with_ja() -> None:
    ev = TranscriptEvent(
        id="seg-2", state="final", en="Hello.", ja="[JA]Hello.", start=0.0, end=1.2
    )
    assert ev.ja == "[JA]Hello."


def test_transcript_final_allows_null_ja() -> None:
    # 翻訳失敗時: final でも ja=null(interfaces.md §1.3)
    ev = TranscriptEvent(id="seg-3", state="final", en="Hello.", ja=None, start=0.0, end=1.2)
    assert ev.ja is None


def test_transcript_interim_must_not_have_ja() -> None:
    with pytest.raises(ValidationError):
        TranscriptEvent(
            id="seg-1", state="interim", en="Hello", ja="こんにちは", start=0.0, end=1.2
        )


def test_transcript_rejects_bad_id_format() -> None:
    with pytest.raises(ValidationError):
        TranscriptEvent(id="segment_1", state="interim", en="x", start=0.0, end=1.0)


def test_transcript_rejects_end_before_start() -> None:
    with pytest.raises(ValidationError):
        TranscriptEvent(id="seg-1", state="interim", en="x", start=5.0, end=1.0)


def test_transcript_rejects_bad_state() -> None:
    with pytest.raises(ValidationError):
        TranscriptEvent(id="seg-1", state="pending", en="x", start=0.0, end=1.0)


# --- error / entity イベント ---


def test_error_event_valid_codes() -> None:
    for code in ("asr_failed", "translate_failed", "quota_warning", "busy"):
        ev = ErrorEvent(code=code, message="m", recoverable=True)
        assert ev.code == code


def test_error_event_rejects_unknown_code() -> None:
    with pytest.raises(ValidationError):
        ErrorEvent(code="oom", message="m", recoverable=False)


def test_entity_event_valid() -> None:
    ev = EntityEvent(
        id="ent-7",
        name="Jerome Powell",
        kind="person",
        summary_ja="FRB議長。",
        sources=[{"title": "Wikipedia", "url": "https://example.com"}],
        first_mentioned_at=130.2,
    )
    assert ev.sources[0].url == "https://example.com"


def test_entity_event_rejects_bad_id() -> None:
    with pytest.raises(ValidationError):
        EntityEvent(
            id="entity-7",
            name="X",
            kind="person",
            summary_ja="",
            sources=[],
            first_mentioned_at=0.0,
        )
