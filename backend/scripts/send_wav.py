#!/usr/bin/env python3
"""WAVファイルを実時間相当の250msチャンクでWebSocketへ送信し、受信イベントを表示する。

使い方:
    python scripts/send_wav.py tests/fixtures/news.wav [ws://127.0.0.1:8000/ws/audio]

WAVは16kHz・モノラル・PCM16であること(spec.md §7)。
"""
import asyncio
import json
import sys
import wave
from typing import Any

import websockets

CHUNK_MS = 250
SAMPLE_RATE = 16000
CHUNK_BYTES = SAMPLE_RATE * 2 * CHUNK_MS // 1000  # 8000バイト
IDLE_TIMEOUT_S = 10.0  # stop送信後、イベントが途絶えたら終了する

START_MSG = {"type": "start", "sample_rate": 16000, "channels": 1, "format": "pcm16"}


def load_wav(path: str) -> bytes:
    with wave.open(path, "rb") as wf:
        if (wf.getframerate(), wf.getnchannels(), wf.getsampwidth()) != (16000, 1, 2):
            raise SystemExit(
                f"WAVは16kHz/mono/PCM16であること: "
                f"rate={wf.getframerate()} ch={wf.getnchannels()} width={wf.getsampwidth()}"
            )
        return wf.readframes(wf.getnframes())


def format_event(event: dict[str, Any]) -> str:
    if event.get("type") == "transcript":
        line = (
            f"[{event['start']:7.2f}-{event['end']:7.2f}s]"
            f"[{event['state']:>7}] {event['en']}"
        )
        if event.get("ja"):
            line += f"\n{'':>29}JA: {event['ja']}"
        return line
    if event.get("type") == "error":
        return f"[error] code={event['code']} recoverable={event['recoverable']}: {event['message']}"
    return json.dumps(event, ensure_ascii=False)


async def receive_loop(ws: Any) -> None:
    while True:
        raw = await ws.recv()
        print(format_event(json.loads(raw)), flush=True)


async def main(path: str, url: str) -> None:
    pcm = load_wav(path)
    duration = len(pcm) / 2 / SAMPLE_RATE
    print(f"送信開始: {path} ({duration:.1f}s) -> {url}", flush=True)

    async with websockets.connect(url) as ws:
        receiver = asyncio.create_task(receive_loop(ws))
        await ws.send(json.dumps(START_MSG))
        for offset in range(0, len(pcm), CHUNK_BYTES):
            await ws.send(pcm[offset : offset + CHUNK_BYTES])
            await asyncio.sleep(CHUNK_MS / 1000)  # 実時間相当のペース
        await ws.send(json.dumps({"type": "stop"}))
        print("--- stop送信。残イベント待ち ---", flush=True)
        try:
            await asyncio.wait_for(asyncio.shield(receiver), timeout=IDLE_TIMEOUT_S)
        except asyncio.TimeoutError:
            pass
        finally:
            receiver.cancel()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    wav_path = sys.argv[1]
    ws_url = sys.argv[2] if len(sys.argv) > 2 else "ws://127.0.0.1:8000/ws/audio"
    asyncio.run(main(wav_path, ws_url))
