"""Silero VADによる本番SpeechDetector実装。

silero-vad(torch依存)はローカル実行専用のため、コンストラクタ内で
遅延importする(CI互換性のため)。
"""


class SileroSpeechDetector:
    """1フレーム(512サンプル @16kHz)の発話確率を返す。"""

    def __init__(self) -> None:
        import torch  # 遅延import(ローカル実行専用)
        from silero_vad import load_silero_vad

        self._torch = torch
        self._model = load_silero_vad()

    def __call__(self, frame: bytes) -> float:
        import numpy as np

        audio = np.frombuffer(frame, dtype=np.int16).astype(np.float32) / 32768.0
        tensor = self._torch.from_numpy(audio)
        return float(self._model(tensor, 16000).item())
