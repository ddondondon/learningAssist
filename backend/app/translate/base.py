"""翻訳抽象インターフェース(interfaces.md §2)。"""
from typing import Protocol


class Translator(Protocol):
    async def translate(
        self, text: str, source: str = "EN", target: str = "JA"
    ) -> str: ...

    @property
    def chars_used(self) -> int:
        """累計翻訳文字数(無料枠監視用)"""
        ...
