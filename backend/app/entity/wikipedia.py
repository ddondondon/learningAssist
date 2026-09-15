"""Wikipedia日本語版 summary APIによる情報取得。

- name_ja で検索(リダイレクト追従)。404なら原語nameで1回だけ再検索し、
  解決した場合はログに記録する(name_ja品質の実態把握用。interfaces.md)
- 両方404 → NO_INFO(「情報なし」カード)
- User-Agentを設定する(Wikipedia利用ルール)
"""
import logging
import urllib.parse
from typing import Any

import httpx

from app.entity.base import NO_INFO, EntityInfo, ExtractedEntity, LookupError_

logger = logging.getLogger(__name__)

BASE_URL = "https://ja.wikipedia.org/api/rest_v1"
USER_AGENT = "learningAssist/0.1 (personal learning project)"


class WikipediaProvider:
    def __init__(
        self,
        base_url: str = BASE_URL,
        transport: Any | None = None,  # テスト用: httpx.MockTransport
    ) -> None:
        self._client = httpx.AsyncClient(
            base_url=base_url,
            headers={"User-Agent": USER_AGENT},
            timeout=15.0,
            follow_redirects=True,
            transport=transport,
        )

    async def lookup(self, entity: ExtractedEntity) -> EntityInfo:
        info = await self._fetch(entity.name_ja)
        if info is not None:
            return info
        if entity.name != entity.name_ja:
            info = await self._fetch(entity.name)  # 表記ゆれ対策の原語再検索
            if info is not None:
                logger.info(
                    "wikipedia fallback resolved: name_ja=%r -> name=%r",
                    entity.name_ja,
                    entity.name,
                )
                return info
        return NO_INFO

    async def _fetch(self, title: str) -> EntityInfo | None:
        """タイトルで要約を取得する。404はNone(見つからず)、他の失敗はLookupError_。"""
        path = "/page/summary/" + urllib.parse.quote(title, safe="")
        try:
            response = await self._client.get(path)
        except httpx.HTTPError as exc:
            raise LookupError_(f"wikipedia request failed: {exc}") from exc
        if response.status_code == 404:
            return None
        if response.status_code != 200:
            raise LookupError_(f"wikipedia HTTP {response.status_code}")
        try:
            data = response.json()
        except ValueError as exc:
            raise LookupError_(f"wikipedia invalid JSON: {exc}") from exc
        return EntityInfo(
            summary_ja=data.get("extract"),
            thumbnail_url=(data.get("thumbnail") or {}).get("source"),
            source_title="Wikipedia",
            source_url=((data.get("content_urls") or {}).get("desktop") or {}).get(
                "page"
            ),
        )

    async def aclose(self) -> None:
        await self._client.aclose()
