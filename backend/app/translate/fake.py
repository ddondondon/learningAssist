"""テスト用FakeTranslator(スタブ — 手順5で実装)。"""


class FakeTranslator:
    """`"[JA]" + text` を返すFake実装(interfaces.md 実装一覧)。

    fail=True の場合は translate() が例外を送出する(翻訳失敗系のテスト用)。
    """

    def __init__(self, fail: bool = False) -> None:
        raise NotImplementedError

    async def translate(
        self, text: str, source: str = "EN", target: str = "JA"
    ) -> str:
        raise NotImplementedError

    @property
    def chars_used(self) -> int:
        raise NotImplementedError
