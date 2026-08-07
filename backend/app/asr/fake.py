"""テスト用FakeASR(スタブ — 手順5で実装)。"""
from collections.abc import Sequence

from app.asr.base import ASRResult, AudioSegment


class FakeASR:
    """指定シナリオ(文字列または例外)を順に返すFake実装。

    script を使い切った後は default を返す。
    """

    def __init__(
        self, script: Sequence[str | Exception] = (), default: str = "hello world."
    ) -> None:
        raise NotImplementedError

    async def transcribe(self, segment: AudioSegment) -> ASRResult:
        raise NotImplementedError
