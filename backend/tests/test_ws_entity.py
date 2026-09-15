"""WSレベル: entityイベントの発行と字幕への非影響。test-plan.md §2 ④(a)。"""
from fastapi.testclient import TestClient

from app.asr.fake import FakeASR
from app.entity.base import EntityInfo, ExtractedEntity
from app.entity.fake import FakeExtractor, FakeInfoProvider
from app.main import create_app
from app.translate.fake import FakeTranslator
from tests.test_segmenter import SILENCE_FRAME, SPEECH_FRAME, fake_detector

START_MSG = {"type": "start", "sample_rate": 16000, "channels": 1, "format": "pcm16"}
AUDIO = SPEECH_FRAME * 32 + SILENCE_FRAME * 32

POWELL = ExtractedEntity(name="Jerome Powell", name_ja="ジェローム・パウエル", kind="person")
POWELL_INFO = EntityInfo(
    summary_ja="FRB議長。",
    thumbnail_url=None,
    source_title="Wikipedia",
    source_url="https://ja.wikipedia.org/wiki/ジェローム・パウエル",
)


def collect_session_events(client: TestClient) -> list[dict]:
    """start→音声→stop。stop後のentityイベントまで含めて受信する。

    サーバーはstop処理の最後にセンチネルとしてsessionを閉じないため、
    entityイベント受信数はイベント内容で判定する。
    """
    with client.websocket_connect("/ws/audio") as ws:
        ws.send_json(START_MSG)
        ws.send_bytes(AUDIO)
        ws.send_json({"type": "stop"})
        events: list[dict] = []
        while True:
            event = ws.receive_json()
            events.append(event)
            if event.get("type") == "entity":
                return events
            if event.get("type") == "error" and event.get("code") == "entity_failed":
                return events


def test_entity_event_emitted_after_finals() -> None:
    client = TestClient(
        create_app(
            asr=FakeASR(script=["Jerome Powell spoke today."]),
            translator=FakeTranslator(),
            detector=fake_detector,
            extractor=FakeExtractor(script=[[POWELL]]),
            info_provider=FakeInfoProvider({"Jerome Powell": POWELL_INFO}),
        )
    )
    events = collect_session_events(client)

    types = [e["type"] for e in events]
    # 字幕(interim/final)が先に届き、entityは後(字幕を遅延させない)
    assert types.index("transcript") < types.index("entity")
    entity = next(e for e in events if e["type"] == "entity")
    assert entity["id"] == "ent-1"
    assert entity["name"] == "Jerome Powell"
    assert entity["name_ja"] == "ジェローム・パウエル"
    assert entity["kind"] == "person"
    assert entity["summary_ja"] == "FRB議長。"
    assert entity["thumbnail_url"] is None
    assert entity["source"]["url"] == POWELL_INFO.source_url
    # 字幕イベントは通常どおり揃っている
    finals = [e for e in events if e.get("type") == "transcript" and e.get("state") == "final"]
    assert len(finals) == 1


def test_extractor_failure_emits_entity_failed_not_breaking_transcripts() -> None:
    client = TestClient(
        create_app(
            asr=FakeASR(script=["Hello world."]),
            translator=FakeTranslator(),
            detector=fake_detector,
            extractor=FakeExtractor(script=[RuntimeError("extraction down")]),
            info_provider=FakeInfoProvider(),
        )
    )
    events = collect_session_events(client)
    finals = [e for e in events if e.get("type") == "transcript" and e.get("state") == "final"]
    assert len(finals) == 1  # 字幕は無影響
    errors = [e for e in events if e.get("type") == "error"]
    assert errors and errors[-1]["code"] == "entity_failed"
    assert errors[-1]["recoverable"] is True
