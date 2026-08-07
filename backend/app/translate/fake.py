"""テスト用FakeTranslator。"""


class FakeTranslator:
    """`"[JA]" + text` を返すFake実装(interfaces.md 実装一覧)。

    fail=True の場合は translate() が例外を送出する(翻訳失敗系のテスト用)。
    """

    def __init__(self, fail: bool = False) -> None:
        self._fail = fail
        self._chars_used = 0

    async def translate(
        self, text: str, source: str = "EN", target: str = "JA"
    ) -> str:
        if self._fail:
            raise RuntimeError("fake translator failure")
        self._chars_used += len(text)
        return "[JA]" + text

    @property
    def chars_used(self) -> int:
        return self._chars_used
