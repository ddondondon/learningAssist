"""WikipediaProvider単体(HTTPモック、CI対象)。test-plan.md §2 ④(b)。"""
import logging
import urllib.parse

import httpx
import pytest

from app.entity.base import ExtractedEntity, LookupError_
from app.entity.wikipedia import WikipediaProvider

POWELL = ExtractedEntity(name="Jerome Powell", name_ja="ジェローム・パウエル", kind="person")
POWELL_VARIANT = ExtractedEntity(name="Jerome Powell", name_ja="ジェロム・パウエル", kind="person")

SUMMARY_JSON = {
    "title": "ジェローム・パウエル",
    "extract": "アメリカ合衆国の銀行家。第16代FRB議長。",
    "thumbnail": {"source": "https://upload.wikimedia.org/powell.jpg"},
    "content_urls": {"desktop": {"page": "https://ja.wikipedia.org/wiki/ジェローム・パウエル"}},
}


def make_provider(handler) -> WikipediaProvider:
    return WikipediaProvider(transport=httpx.MockTransport(handler))


async def test_lookup_success_builds_url_and_parses_summary() -> None:
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        # request.url.path はデコード済み。エンコードはraw_pathで確認する
        captured["path"] = request.url.path
        captured["raw_path"] = request.url.raw_path.decode()
        captured["ua"] = request.headers.get("User-Agent", "")
        return httpx.Response(200, json=SUMMARY_JSON)

    provider = make_provider(handler)
    info = await provider.lookup(POWELL)

    assert captured["path"] == "/api/rest_v1/page/summary/ジェローム・パウエル"
    assert (
        urllib.parse.quote("ジェローム・パウエル", safe="") in captured["raw_path"]
    )  # ワイヤ上はURLエンコード済み
    assert "learningAssist" in captured["ua"]  # User-Agent設定(利用ルール)
    assert info.summary_ja == SUMMARY_JSON["extract"]
    assert info.thumbnail_url == "https://upload.wikimedia.org/powell.jpg"
    assert info.source_url == "https://ja.wikipedia.org/wiki/ジェローム・パウエル"
    assert info.source_title == "Wikipedia"


async def test_redirect_is_followed() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if "%E6%97%A7%E5%90%8D" in str(request.url):  # 「旧名」→ リダイレクト
            return httpx.Response(
                301, headers={"Location": str(request.url).replace("%E6%97%A7%E5%90%8D", "X")}
            )
        return httpx.Response(200, json=SUMMARY_JSON)

    provider = make_provider(handler)
    info = await provider.lookup(ExtractedEntity(name="Old", name_ja="旧名", kind="topic"))
    assert info.summary_ja is not None


async def test_404_falls_back_to_original_name_and_logs(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """name_jaで404 → 原語nameで1回再検索。解決した場合はログに記録する。"""
    requested_paths: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested_paths.append(urllib.parse.unquote(request.url.path))
        if "ジェロム・パウエル" in urllib.parse.unquote(request.url.path):
            return httpx.Response(404, json={"type": "not_found"})
        return httpx.Response(200, json=SUMMARY_JSON)

    caplog.set_level(logging.INFO, logger="app.entity.wikipedia")
    provider = make_provider(handler)
    info = await provider.lookup(POWELL_VARIANT)

    assert len(requested_paths) == 2
    assert "ジェロム・パウエル" in requested_paths[0]
    assert "Jerome Powell" in requested_paths[1]
    assert info.summary_ja is not None  # フォールバックで解決
    assert any("fallback" in r.getMessage().lower() for r in caplog.records)  # ログ記録


async def test_both_404_returns_no_info() -> None:
    provider = make_provider(lambda req: httpx.Response(404, json={"type": "not_found"}))
    info = await provider.lookup(POWELL)
    assert info.is_empty  # 「情報なし」カード用(例外にしない)


async def test_server_error_raises_lookup_error() -> None:
    provider = make_provider(lambda req: httpx.Response(503))
    with pytest.raises(LookupError_):
        await provider.lookup(POWELL)


async def test_network_error_raises_lookup_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("network down")

    provider = make_provider(handler)
    with pytest.raises(LookupError_):
        await provider.lookup(POWELL)
