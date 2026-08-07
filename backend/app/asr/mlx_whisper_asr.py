"""mlx-whisperによる本番ASR実装(スタブ — 手順5で実装)。

mlx-whisperはmacOS専用のため、モジュールトップでimportせず
コンストラクタ内で遅延importする(CI互換性のため)。
"""
from app.asr.base import ASRResult, AudioSegment


class MlxWhisperASR:
    def __init__(self, model_name: str = "small") -> None:
        raise NotImplementedError

    async def transcribe(self, segment: AudioSegment) -> ASRResult:
        raise NotImplementedError
