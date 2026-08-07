"""mlx-whisperによる本番ASR実装。

mlx-whisperはmacOS専用のため、モジュールトップでimportせず
コンストラクタ内で遅延importする(CI互換性のため)。
"""
import asyncio
from typing import Any

from app.asr.base import ASRResult, AudioSegment


class MlxWhisperASR:
    """キュー投入型(直列処理)のmlx-whisperラッパー。

    asyncio.Lock で直列化し、推論本体はスレッドに逃がしてイベントループを
    ブロックしない。将来のワーカー多重化はこのクラスの内部で行う。
    """

    def __init__(self, model_name: str = "small") -> None:
        import mlx_whisper  # 遅延import(macOS専用。CIでは評価されない)

        self._mlx_whisper = mlx_whisper
        self._model_repo = f"mlx-community/whisper-{model_name}-mlx"
        self._lock = asyncio.Lock()

    async def transcribe(self, segment: AudioSegment) -> ASRResult:
        async with self._lock:
            return await asyncio.to_thread(self._transcribe_sync, segment)

    def _transcribe_sync(self, segment: AudioSegment) -> ASRResult:
        import numpy as np

        audio = (
            np.frombuffer(segment.pcm16, dtype=np.int16).astype(np.float32) / 32768.0
        )
        result: dict[str, Any] = self._mlx_whisper.transcribe(
            audio, path_or_hf_repo=self._model_repo, language="en"
        )
        return ASRResult(
            text=str(result["text"]).strip(), language=str(result.get("language", "en"))
        )
