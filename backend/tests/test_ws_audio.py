"""WebSocketエンドポイント: Fake注入での一連フローと同時接続拒否。

DI方式(create_appへのキーワード引数注入)は手順5実装前に人間の承認を得ること。
"""
from fastapi.testclient import TestClient

from app.asr.fake import FakeASR
from app.main import create_app
from app.translate.fake import FakeTranslator
from tests.test_segmenter import SILENCE_FRAME, SPEECH_FRAME, fake_detector

START_MSG = {"type": "start", "sample_rate": 16000, "channels": 1, "format": "pcm16"}


def make_client(asr: FakeASR | None = None) -> TestClient:
    app = create_app(
        asr=asr or FakeASR(script=["Hello world."]),
        translator=FakeTranslator(),
        detector=fake_detector,
    )
    return TestClient(app)


def test_wav_flow_emits_interim_and_final() -> None:
    client = make_client()
    with client.websocket_connect("/ws/audio") as ws:
        ws.send_json(START_MSG)
        ws.send_bytes(SPEECH_FRAME * 32 + SILENCE_FRAME * 32)
        ws.send_json({"type": "stop"})

        first = ws.receive_json()
        second = ws.receive_json()
        assert first["type"] == "transcript"
        assert first["state"] == "interim"
        assert first["en"] == "Hello world."
        assert first["ja"] is None
        assert second["state"] == "final"
        assert second["ja"] == "[JA]Hello world."
        assert second["id"] == first["id"]


def test_second_connection_rejected_with_busy() -> None:
    client = make_client()
    with client.websocket_connect("/ws/audio") as ws1:
        ws1.send_json(START_MSG)
        with client.websocket_connect("/ws/audio") as ws2:
            data = ws2.receive_json()
            assert data["type"] == "error"
            assert data["code"] == "busy"
            assert data["recoverable"] is False


def test_reconnect_after_disconnect_is_allowed() -> None:
    client = make_client()
    with client.websocket_connect("/ws/audio") as ws1:
        ws1.send_json(START_MSG)
    # 1本目切断後は新規接続できる(busyにならない)
    with client.websocket_connect("/ws/audio") as ws2:
        ws2.send_json(START_MSG)
        ws2.send_json({"type": "stop"})
