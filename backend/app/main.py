"""FastAPIエントリポイント。

DI方式(承認済み): create_app のキーワード引数に抽象IF実装を注入する。
設定の検証は起動時(create_app)に行い(フェイルファスト)、本番実装の実体化は
従来どおり遅延importで行う。モジュールimport時にmlx_whisper等は評価されない。
"""
import asyncio
import contextlib
import logging
import os
from collections.abc import AsyncIterator

from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from app.asr.base import ASREngine
from app.asr.warmup import warmup_asr
from app.entity.base import EntityExtractor, EntityInfoProvider
from app.entity.select import ExtractorChoice, resolve_extractor
from app.entity.worker import DEFAULT_BUFFER_SECONDS, EntityWorker
from app.pipeline.pipeline import TranscriptionPipeline
from app.pipeline.scheduler import AsyncioScheduler
from app.pipeline.segmenter import SegmenterConfig, SpeechDetector, VADSegmenter
from app.translate.base import Translator
from app.translate.deepl import is_quota_exceeded
from app.translate.select import TranslatorChoice, resolve_translator
from app.ws.messages import (
    ErrorEvent,
    ServerEvent,
    StartMessage,
    TranscriptEvent,
    parse_control_message,
)

logger = logging.getLogger(__name__)

# uvicorn実行時にアプリのINFOログ(ウォームアップ・usage・処理速度)を表示する。
# 既にハンドラが設定済みの環境(pytest等)では何もしない
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
)

DEFAULT_QUOTA_WARNING_RATIO = 0.8


def _default_asr() -> ASREngine:
    from app.asr.mlx_whisper_asr import MlxWhisperASR  # 遅延import(macOS専用)

    return MlxWhisperASR(model_name=os.getenv("ASR_MODEL", "small"))


def _default_detector() -> SpeechDetector:
    from app.pipeline.silero import SileroSpeechDetector  # 遅延import(torch依存)

    return SileroSpeechDetector()


def _build_translator(choice: TranslatorChoice) -> Translator:
    if choice == "deepl":
        from app.translate.deepl import DeepLTranslator

        return DeepLTranslator(api_key=os.environ["DEEPL_API_KEY"])
    from app.translate.fake import FakeTranslator

    return FakeTranslator()


def _build_extractor(choice: ExtractorChoice) -> EntityExtractor:
    if choice == "claude":
        from app.entity.claude import DEFAULT_MODEL, ClaudeExtractor

        return ClaudeExtractor(
            api_key=os.environ["ANTHROPIC_API_KEY"],
            model=os.getenv("ANTHROPIC_MODEL", DEFAULT_MODEL),
        )
    from app.entity.fake import FakeExtractor

    return FakeExtractor()


def _build_info_provider() -> EntityInfoProvider:
    from app.entity.wikipedia import WikipediaProvider

    return WikipediaProvider()


async def _close_quietly(obj: object) -> None:
    aclose = getattr(obj, "aclose", None)
    if aclose is not None:
        with contextlib.suppress(Exception):
            await aclose()


async def _log_official_usage(translator: Translator, when: str) -> None:
    """usage APIを持つ翻訳係なら公式使用量をログに出す。"""
    get_usage = getattr(translator, "get_usage", None)
    if get_usage is None:
        return
    try:
        usage = await get_usage()
    except Exception as exc:
        logger.warning("DeepL usage fetch failed (%s): %s", when, exc)
        return
    logger.info(
        "DeepL usage (%s): %d / %d chars (%.1f%%)",
        when,
        usage.character_count,
        usage.character_limit,
        usage.character_count / usage.character_limit * 100,
    )


def create_app(
    *,
    asr: ASREngine | None = None,
    translator: Translator | None = None,
    detector: SpeechDetector | None = None,
    segmenter_config: SegmenterConfig | None = None,
    quota_warning_ratio: float | None = None,  # 未指定時はQUOTA_WARNING_RATIO(default 0.8)
    extractor: "EntityExtractor | None" = None,  # スライス④: エンティティ抽出(テスト注入用)
    info_provider: "EntityInfoProvider | None" = None,  # スライス④: 情報取得(テスト注入用)
    entity_buffer_seconds: float | None = None,  # 未指定時はENTITY_BUFFER_SECONDS(default 30)
) -> FastAPI:
    """アプリを生成する。テストはFake実装を注入し、本番は省略時デフォルトを使う。"""
    # 設定検証は起動時に実施(フェイルファスト)。実体化はstart受信時まで遅延
    translator_choice: TranslatorChoice | None = None
    if translator is None:
        translator_choice, warn_fallback = resolve_translator(
            os.getenv("TRANSLATOR") or None, os.getenv("DEEPL_API_KEY") or None
        )
        if warn_fallback:
            logger.warning(
                "DEEPL_API_KEY未設定のためFakeTranslator([JA]仮訳)で動作します"
            )
    ratio = (
        quota_warning_ratio
        if quota_warning_ratio is not None
        else float(os.getenv("QUOTA_WARNING_RATIO", str(DEFAULT_QUOTA_WARNING_RATIO)))
    )
    extractor_choice: ExtractorChoice | None = None
    if extractor is None:
        extractor_choice, warn_extractor = resolve_extractor(
            os.getenv("EXTRACTOR") or None, os.getenv("ANTHROPIC_API_KEY") or None
        )
        if warn_extractor:
            logger.warning(
                "ANTHROPIC_API_KEY未設定のためエンティティ抽出はFake(カードなし)で動作します"
            )
    buffer_seconds = (
        entity_buffer_seconds
        if entity_buffer_seconds is not None
        else float(os.getenv("ENTITY_BUFFER_SECONDS", str(DEFAULT_BUFFER_SECONDS)))
    )

    @contextlib.asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # ウォームアップと起動時usageログはバックグラウンドで実行し、起動をブロックしない
        async def startup_tasks() -> None:
            warmup_target = asr if asr is not None else _default_asr()
            await warmup_asr(warmup_target)
            if translator_choice == "deepl":
                startup_translator = _build_translator("deepl")
                try:
                    await _log_official_usage(startup_translator, "startup")
                finally:
                    await startup_translator.aclose()  # type: ignore[attr-defined]

        task = asyncio.create_task(startup_tasks())
        yield
        if not task.done():
            task.cancel()

    app = FastAPI(title="learningAssist backend", lifespan=lifespan)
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
        session_translator: Translator | None = None
        entity_worker: EntityWorker | None = None
        session_extractor: EntityExtractor | None = None
        session_provider: EntityInfoProvider | None = None

        async def close_entity_resources() -> None:
            nonlocal session_extractor, session_provider
            calls = getattr(session_extractor, "calls", None)
            input_chars = getattr(session_extractor, "input_chars", None)
            if isinstance(calls, int):
                logger.info(
                    "entity extraction cost (session): %d calls, %s input chars",
                    calls,
                    input_chars,
                )
            if session_extractor is not None and extractor is None:  # 注入品は呼び出し側管理
                await _close_quietly(session_extractor)
            if session_provider is not None and info_provider is None:
                await _close_quietly(session_provider)
            session_extractor = None
            session_provider = None

        async def close_session_translator() -> None:
            nonlocal session_translator
            if session_translator is None:
                return
            await _log_official_usage(session_translator, "session end")
            logger.info(
                "session translated chars (increment): %d",
                session_translator.chars_used,
            )
            aclose = getattr(session_translator, "aclose", None)
            if aclose is not None and translator is None:  # 注入品は呼び出し側の管理
                await aclose()
            session_translator = None

        async def notify_quota_if_needed() -> None:
            """公式usageベースのquota警告(1セッション1回 = start時に判定)。"""
            assert session_translator is not None
            get_usage = getattr(session_translator, "get_usage", None)
            if get_usage is None:
                return
            try:
                usage = await get_usage()
            except Exception as exc:
                logger.warning("DeepL usage fetch failed (session start): %s", exc)
                return
            if is_quota_exceeded(usage, ratio):
                await emit(
                    ErrorEvent(
                        code="quota_warning",
                        message=(
                            f"DeepL usage {usage.character_count}/{usage.character_limit}"
                            f" exceeds {ratio:.0%} threshold"
                        ),
                        recoverable=True,
                    )
                )

        try:
            while True:
                message = await websocket.receive()
                if message["type"] == "websocket.disconnect":
                    break
                if message.get("text") is not None:
                    control = parse_control_message(message["text"])
                    if isinstance(control, StartMessage):
                        session_translator = (
                            translator
                            if translator is not None
                            else _build_translator(translator_choice or "fake")
                        )
                        session_extractor = (
                            extractor
                            if extractor is not None
                            else _build_extractor(extractor_choice or "fake")
                        )
                        session_provider = (
                            info_provider
                            if info_provider is not None
                            else _build_info_provider()
                        )
                        entity_worker = EntityWorker(
                            extractor=session_extractor,
                            info_provider=session_provider,
                            emit=emit,
                            buffer_seconds=buffer_seconds,
                        )

                        async def emit_with_entity_tee(event: ServerEvent) -> None:
                            await emit(event)
                            # final確定テキストをエンティティワーカーへ流す(非ブロッキング)
                            if (
                                entity_worker is not None
                                and isinstance(event, TranscriptEvent)
                                and event.state == "final"
                            ):
                                entity_worker.add_final(event.en, event.start, event.end)

                        pipeline = TranscriptionPipeline(
                            segmenter=VADSegmenter(
                                detector if detector is not None else _default_detector(),
                                segmenter_config or SegmenterConfig(),
                            ),
                            asr=asr if asr is not None else _default_asr(),
                            translator=session_translator,
                            emit=emit_with_entity_tee,
                            scheduler=AsyncioScheduler(),
                        )
                        logger.info("session started")
                        await notify_quota_if_needed()
                    else:  # stop
                        if pipeline is not None:
                            await pipeline.finish()
                            pipeline = None
                        if entity_worker is not None:
                            await entity_worker.flush()
                            entity_worker = None
                        await close_entity_resources()
                        await close_session_translator()
                        logger.info("session stopped")
                elif message.get("bytes") is not None and pipeline is not None:
                    await pipeline.process_chunk(message["bytes"])
        except WebSocketDisconnect:
            pass
        finally:
            if pipeline is not None:
                pipeline.abort()
            if entity_worker is not None:
                entity_worker.abort()
            with contextlib.suppress(Exception):
                await close_entity_resources()
            with contextlib.suppress(Exception):
                await close_session_translator()
            app.state.busy = False

    return app


app = create_app()
