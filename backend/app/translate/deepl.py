"""DeepL API(無料枠)による本番Translator実装。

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
    return usage.character_count >= usage.character_limit * ratio


class DeepLTranslator:
    """DeepL API Free エンドポイント(api-free.deepl.com)への接続。"""

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api-free.deepl.com/v2",
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._client = httpx.AsyncClient(
            base_url=base_url,
            headers={"Authorization": f"DeepL-Auth-Key {api_key}"},
            timeout=15.0,
            transport=transport,
        )
        self._chars_used = 0

    async def translate(
        self, text: str, source: str = "EN", target: str = "JA"
    ) -> str:
        try:
            response = await self._client.post(
                "/translate",
                data={"text": text, "source_lang": source, "target_lang": target},
            )
            response.raise_for_status()
            translated = response.json()["translations"][0]["text"]
        except httpx.HTTPError as exc:
            raise TranslationError(f"DeepL translate failed: {exc}") from exc
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise TranslationError(f"unexpected DeepL response: {exc}") from exc
        self._chars_used += len(text)  # 成功時のみカウント
        return str(translated)

    @property
    def chars_used(self) -> int:
        return self._chars_used

    async def get_usage(self) -> Usage:
        try:
            response = await self._client.get("/usage")
            response.raise_for_status()
            data = response.json()
            return Usage(
                character_count=int(data["character_count"]),
                character_limit=int(data["character_limit"]),
            )
        except httpx.HTTPError as exc:
            raise TranslationError(f"DeepL usage failed: {exc}") from exc
        except (KeyError, TypeError, ValueError) as exc:
            raise TranslationError(f"unexpected DeepL usage response: {exc}") from exc

    async def aclose(self) -> None:
        await self._client.aclose()
