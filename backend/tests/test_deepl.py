"""DeepLクライアント単体(HTTPモック、CI対象・キー不要)。test-plan.md §2(b)。"""
from urllib.parse import parse_qs

import httpx
import pytest

from app.translate.deepl import (
    DeepLTranslator,
    TranslationError,
    Usage,
    is_quota_exceeded,
)

TRANSLATE_OK = {
    "translations": [{"detected_source_language": "EN", "text": "こんにちは、世界。"}]
}


def make_translator(handler) -> DeepLTranslator:
    return DeepLTranslator(api_key="test-key", transport=httpx.MockTransport(handler))


async def test_translate_builds_correct_request() -> None:
    captured: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["auth"] = request.headers.get("Authorization", "")
        captured["body"] = request.read().decode()
        return httpx.Response(200, json=TRANSLATE_OK)

    translator = make_translator(handler)
    result = await translator.translate("Hello, world.")
    assert result == "こんにちは、世界。"
    assert captured["url"] == "https://api-free.deepl.com/v2/translate"
    assert captured["auth"] == "DeepL-Auth-Key test-key"
    params = parse_qs(captured["body"])
    assert params["text"] == ["Hello, world."]
    assert params["source_lang"] == ["EN"]
    assert params["target_lang"] == ["JA"]


async def test_translate_counts_chars_on_success() -> None:
    translator = make_translator(lambda req: httpx.Response(200, json=TRANSLATE_OK))
    assert translator.chars_used == 0
    await translator.translate("abcde")  # 5文字
    await translator.translate("xyz")  # 3文字
    assert translator.chars_used == 8


async def test_translate_http_error_raises_and_not_counted() -> None:
    translator = make_translator(
        lambda req: httpx.Response(456, json={"message": "Quota exceeded"})
    )
    with pytest.raises(TranslationError):
        await translator.translate("Hello.")
    assert translator.chars_used == 0  # 失敗時はカウントしない


async def test_translate_network_error_raises() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused")

    translator = make_translator(handler)
    with pytest.raises(TranslationError):
        await translator.translate("Hello.")


async def test_translate_unexpected_payload_raises() -> None:
    translator = make_translator(
        lambda req: httpx.Response(200, json={"unexpected": True})
    )
    with pytest.raises(TranslationError):
        await translator.translate("Hello.")


async def test_get_usage_parses_response() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "https://api-free.deepl.com/v2/usage"
        assert request.headers.get("Authorization") == "DeepL-Auth-Key test-key"
        return httpx.Response(
            200, json={"character_count": 13, "character_limit": 1_000_000}
        )

    translator = make_translator(handler)
    assert await translator.get_usage() == Usage(13, 1_000_000)


async def test_get_usage_error_raises() -> None:
    translator = make_translator(lambda req: httpx.Response(500))
    with pytest.raises(TranslationError):
        await translator.get_usage()


def test_is_quota_exceeded_threshold() -> None:
    # character_limit を分母とする(50万等のハードコード禁止。interfaces.md §1.3)
    assert is_quota_exceeded(Usage(800_000, 1_000_000), 0.8) is True
    assert is_quota_exceeded(Usage(799_999, 1_000_000), 0.8) is False
    assert is_quota_exceeded(Usage(250_001, 500_000), 0.5) is True
    assert is_quota_exceeded(Usage(0, 1_000_000), 0.8) is False
