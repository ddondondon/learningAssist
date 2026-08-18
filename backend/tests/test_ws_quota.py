"""quota_warning発火(公式usageベース・閾値・1セッション1回)のWSレベル検証。"""
from fastapi.testclient import TestClient

from app.asr.fake import FakeASR
from app.main import create_app
from app.translate.deepl import Usage
from app.translate.fake import FakeTranslator
from tests.test_segmenter import SILENCE_FRAME, SPEECH_FRAME, fake_detector

START_MSG = {"type": "start", "sample_rate": 16000, "channels": 1, "format": "pcm16"}
AUDIO = SPEECH_FRAME * 32 + SILENCE_FRAME * 32


class UsageFakeTranslator(FakeTranslator):
    """usage APIを持つFake(quota判定の検証用)。"""

    def __init__(self, character_count: int, character_limit: int) -> None:
        super().__init__()
        self._usage = Usage(character_count, character_limit)
        self.usage_calls = 0

    async def get_usage(self) -> Usage:
        self.usage_calls += 1
        return self._usage


def make_client(translator: FakeTranslator, ratio: float = 0.8) -> TestClient:
    app = create_app(
        asr=FakeASR(script=["Hello world.", "Second one."]),
        translator=translator,
        detector=fake_detector,
        quota_warning_ratio=ratio,
    )
    return TestClient(app)


def run_session(ws) -> list[dict]:
    """start→音声→stop を行い、セグメント1件のfinalまでのイベントを収集する。"""
    ws.send_json(START_MSG)
    ws.send_bytes(AUDIO)
    ws.send_json({"type": "stop"})
    events = []
    while True:
        event = ws.receive_json()
        events.append(event)
        if event.get("type") == "transcript" and event.get("state") == "final":
            return events


def test_quota_warning_emitted_when_over_threshold() -> None:
    client = make_client(UsageFakeTranslator(850_000, 1_000_000), ratio=0.8)
    with client.websocket_connect("/ws/audio") as ws:
        events = run_session(ws)
    warnings = [e for e in events if e.get("code") == "quota_warning"]
    assert len(warnings) == 1
    assert warnings[0]["recoverable"] is True
    assert events[0]["code"] == "quota_warning"  # セッション冒頭で1回通知


def test_no_quota_warning_below_threshold() -> None:
    client = make_client(UsageFakeTranslator(100_000, 1_000_000), ratio=0.8)
    with client.websocket_connect("/ws/audio") as ws:
        events = run_session(ws)
    assert [e for e in events if e.get("code") == "quota_warning"] == []


def test_quota_warning_once_per_session_fires_again_on_restart() -> None:
    # 1セッション1回 = start〜stopごと。同一接続で再startすれば再度通知される
    client = make_client(UsageFakeTranslator(900_000, 1_000_000), ratio=0.8)
    with client.websocket_connect("/ws/audio") as ws:
        first = run_session(ws)
        second = run_session(ws)
    assert len([e for e in first if e.get("code") == "quota_warning"]) == 1
    assert len([e for e in second if e.get("code") == "quota_warning"]) == 1


def test_translator_without_usage_api_never_warns() -> None:
    # FakeTranslator(usage APIなし)構成ではquota_warningを出さない
    client = make_client(FakeTranslator())
    with client.websocket_connect("/ws/audio") as ws:
        events = run_session(ws)
    assert [e for e in events if e.get("code") == "quota_warning"] == []
