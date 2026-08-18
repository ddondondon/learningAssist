"""DeepL API(無料枠)による本番Translator実装(スタブ — 手順4で実装)。

- `Translator` 抽象IF準拠(translate / chars_used)
- usage APIで公式の累計使用量を取得する(quota判定は character_limit を分母とし、
  上限値をハードコードしない。interfaces.md §1.3)
- HTTP通信は httpx を使用し、テストでは transport 注入でモックする
"""
from dataclasses import dataclass

import httpx


class TranslationError(RuntimeError):
    """翻訳失敗(HTTP・ネットワーク・レスポンス解釈の失敗)。"""


@dataclass(frozen=True)
class Usage:
    """DeepL usage APIの結果(累計使用文字数と上限)。"""

    character_count: int
    character_limit: int


def is_quota_exceeded(usage: Usage, ratio: float) -> bool:
    """累計使用量が character_limit × ratio 以上なら True。"""
    raise NotImplementedError


class DeepLTranslator:
    """DeepL API Free エンドポイント(api-free.deepl.com)への接続。"""

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api-free.deepl.com/v2",
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        raise NotImplementedError

    async def translate(
        self, text: str, source: str = "EN", target: str = "JA"
    ) -> str:
        raise NotImplementedError

    @property
    def chars_used(self) -> int:
        raise NotImplementedError

    async def get_usage(self) -> Usage:
        raise NotImplementedError

    async def aclose(self) -> None:
        raise NotImplementedError
