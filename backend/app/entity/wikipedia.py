"""Wikipedia日本語版 summary APIによる情報取得(スタブ — 手順4で実装)。

- name_ja で検索(リダイレクト追従)。404なら原語nameで1回だけ再検索し、
  解決した場合はログに記録する(name_ja品質の実態把握用。interfaces.md)
- 両方404 → NO_INFO(「情報なし」カード)
- User-Agentを設定する(Wikipedia利用ルール)
"""
from typing import Any

from app.entity.base import EntityInfo, ExtractedEntity

BASE_URL = "https://ja.wikipedia.org/api/rest_v1"
USER_AGENT = "learningAssist/0.1 (personal learning project)"


class WikipediaProvider:
    def __init__(
        self,
        base_url: str = BASE_URL,
        transport: Any | None = None,  # テスト用: httpx.MockTransport
    ) -> None:
        raise NotImplementedError

    async def lookup(self, entity: ExtractedEntity) -> EntityInfo:
        raise NotImplementedError

    async def aclose(self) -> None:
        raise NotImplementedError
