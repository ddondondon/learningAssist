"""テスト用FakeASR。"""
from collections.abc import Sequence

from app.asr.base import ASRResult, AudioSegment


class FakeASR:
    """指定シナリオ(文字列または例外)を順に返すFake実装。

    script を使い切った後は default を返す。
    """

    def __init__(
        self, script: Sequence[str | Exception] = (), default: str = "hello world."
    ) -> None:
        self._script: list[str | Exception] = list(script)
        self._default = default

    async def transcribe(self, segment: AudioSegment) -> ASRResult:
        item: str | Exception = self._script.pop(0) if self._script else self._default
        if isinstance(item, Exception):
            raise item
        return ASRResult(text=item, language="en")
