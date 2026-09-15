"""Wikipedia実接続テスト(test-plan.md §3)。

実ネットワークを使うためCI除外(`pytest -m wikipedia`)。最小の呼び出しのみ。
"""
import pytest

from app.entity.base import ExtractedEntity

pytestmark = pytest.mark.wikipedia


async def test_live_summary_for_known_entity() -> None:
    from app.entity.wikipedia import WikipediaProvider

    provider = WikipediaProvider()
    try:
        info = await provider.lookup(
            ExtractedEntity(
                name="Jerome Powell", name_ja="ジェローム・パウエル", kind="person"
            )
        )
        assert info.summary_ja  # 要約が取得できる(内容は問わない)
        assert info.source_url and "wikipedia.org" in info.source_url
    finally:
        await provider.aclose()


async def test_live_nonexistent_entity_returns_no_info() -> None:
    from app.entity.wikipedia import WikipediaProvider

    provider = WikipediaProvider()
    try:
        info = await provider.lookup(
            ExtractedEntity(
                name="Nonexistent Entity XYZ123",
                name_ja="存在しないエンティティXYZ123",
                kind="topic",
            )
        )
        assert info.is_empty  # 「情報なし」変換
    finally:
        await provider.aclose()
