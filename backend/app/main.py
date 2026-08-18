"""FastAPIエントリポイント。

DI方式(承認済み 2026-08-07): create_app のキーワード引数に抽象IF実装を注入する。
省略時は接続の start メッセージ受信時に本番実装(mlx-whisper / Silero VAD)を
遅延importで解決する。モジュールimport時には評価されない(CI互換性)。
"""
import logging
import os

from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from app.asr.base import ASREngine
from app.pipeline.pipeline import TranscriptionPipeline
from app.pipeline.segmenter import SegmenterConfig, SpeechDetector, VADSegmenter
from app.translate.base import Translator
from app.ws.messages import ErrorEvent, ServerEvent, StartMessage, parse_control_message

logger = logging.getLogger(__name__)


def _default_asr() -> ASREngine:
    from app.asr.mlx_whisper_asr import MlxWhisperASR  # 遅延import(macOS専用)

    return MlxWhisperASR(model_name=os.getenv("ASR_MODEL", "small"))


def _default_detector() -> SpeechDetector:
    from app.pipeline.silero import SileroSpeechDetector  # 遅延import(torch依存)

    return SileroSpeechDetector()


def _default_translator() -> Translator:
    # スライス①はFake翻訳。DeepLTranslatorはスライス③で実装・切替する
    from app.translate.fake import FakeTranslator

    return FakeTranslator()


def create_app(
    *,
    asr: ASREngine | None = None,
    translator: Translator | None = None,
    detector: SpeechDetector | None = None,
    segmenter_config: SegmenterConfig | None = None,
    quota_warning_ratio: float | None = None,  # 未指定時はQUOTA_WARNING_RATIO(default 0.8)
) -> FastAPI:
    """アプリを生成する。テストはFake実装を注入し、本番は省略時デフォルトを使う。"""
    app = FastAPI(title="learningAssist backend")
    app.state.busy = False  # 同時接続1の管理(spec.md: シングルユーザー前提)

    @app.websocket("/ws/audio")
    async def ws_audio(websocket: WebSocket) -> None:
        await websocket.accept()
        if app.state.busy:
            busy_event = ErrorEvent(
                code="busy",
                message="another session is active",
                recoverable=False,
            )
            await websocket.send_text(busy_event.model_dump_json())
            await websocket.close()
            return
        app.state.busy = True

        async def emit(event: ServerEvent) -> None:
            await websocket.send_text(event.model_dump_json())

        pipeline: TranscriptionPipeline | None = None
        try:
            while True:
                message = await websocket.receive()
                if message["type"] == "websocket.disconnect":
                    break
                if message.get("text") is not None:
                    control = parse_control_message(message["text"])
                    if isinstance(control, StartMessage):
                        pipeline = TranscriptionPipeline(
                            segmenter=VADSegmenter(
                                detector if detector is not None else _default_detector(),
                                segmenter_config or SegmenterConfig(),
                            ),
                            asr=asr if asr is not None else _default_asr(),
                            translator=(
                                translator if translator is not None else _default_translator()
                            ),
                            emit=emit,
                        )
                        logger.info("session started")
                    else:  # stop
                        if pipeline is not None:
                            await pipeline.finish()
                            pipeline = None
                        logger.info("session stopped")
                elif message.get("bytes") is not None and pipeline is not None:
                    await pipeline.process_chunk(message["bytes"])
        except WebSocketDisconnect:
            pass
        finally:
            app.state.busy = False

    return app


app = create_app()
