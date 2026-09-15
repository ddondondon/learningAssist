"""ClaudeExtractor単体(HTTPモック、CI対象・キー不要)。test-plan.md §2 ④(b)。

公式anthropic SDKにMockTransportのクライアントを注入し、実通信なしで
リクエスト組み立て・応答解釈・エラー変換・コストカウンタを検証する。
注意: anthropic SDK(1.5系)はHTTP層に httpx ではなく後継の httpx2 を使うため、
注入するクライアントも httpx2 で構築する(APIはhttpx互換)。
"""
import json

import httpx2 as httpx
import pytest

from app.entity.base import ExtractionError
from app.entity.claude import ClaudeExtractor

NEWS_TEXT = "Jerome Powell spoke about interest rates."
KNOWN = ["Donald Trump", "White House"]

VALID_ENTITIES = [
    {"name": "Jerome Powell", "name_ja": "ジェローム・パウエル", "kind": "person"},
]


def api_response(payload: object) -> httpx.Response:
    """Anthropic Messages APIの応答形(構造化出力のJSONをtextブロックで返す)。"""
    return httpx.Response(
        200,
        json={
            "id": "msg_test",
            "type": "message",
            "role": "assistant",
            "model": "claude-haiku-4-5-20251001",
            "content": [{"type": "text", "text": json.dumps(payload)}],
            "stop_reason": "end_turn",
            "usage": {"input_tokens": 500, "output_tokens": 100},
        },
    )


def make_extractor(handler) -> ClaudeExtractor:
    http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return ClaudeExtractor(api_key="test-key", http_client=http_client)


async def test_request_contains_model_text_and_known_names() -> None:
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["body"] = json.loads(request.content)
        return api_response({"entities": VALID_ENTITIES})

    extractor = make_extractor(handler)
    result = await extractor.extract(NEWS_TEXT, KNOWN)

    assert captured["url"].endswith("/v1/messages")
    body = captured["body"]
    assert body["model"] == "claude-haiku-4-5"
    prompt = json.dumps(body["messages"], ensure_ascii=False)
    assert NEWS_TEXT in prompt
    for known in KNOWN:  # 既出リスト(原語)がプロンプトに含まれる
        assert known in prompt
    assert len(result) == 1
    assert result[0].name == "Jerome Powell"
    assert result[0].name_ja == "ジェローム・パウエル"
    assert result[0].kind == "person"


async def test_empty_entities_returns_empty_list() -> None:
    extractor = make_extractor(lambda req: api_response({"entities": []}))
    assert await extractor.extract(NEWS_TEXT, []) == []


async def test_invalid_json_raises_extraction_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        response = api_response({})
        # textブロックが壊れたJSONを返すケース
        data = response.json()
        data["content"] = [{"type": "text", "text": "not-json{{"}]
        return httpx.Response(200, json=data)

    extractor = make_extractor(handler)
    with pytest.raises(ExtractionError):
        await extractor.extract(NEWS_TEXT, [])


async def test_schema_violation_raises_extraction_error() -> None:
    # kindが規定外(place)のエンティティはバッチごと破棄
    extractor = make_extractor(
        lambda req: api_response(
            {"entities": [{"name": "Tokyo", "name_ja": "東京", "kind": "place"}]}
        )
    )
    with pytest.raises(ExtractionError):
        await extractor.extract(NEWS_TEXT, [])


async def test_http_error_raises_extraction_error() -> None:
    extractor = make_extractor(
        lambda req: httpx.Response(500, json={"type": "error", "error": {"type": "api_error", "message": "boom"}})
    )
    with pytest.raises(ExtractionError):
        await extractor.extract(NEWS_TEXT, [])


async def test_cost_counters_accumulate() -> None:
    extractor = make_extractor(lambda req: api_response({"entities": []}))
    assert extractor.calls == 0
    await extractor.extract("abcde", [])
    await extractor.extract("xyz", [])
    assert extractor.calls == 2
    assert extractor.input_chars == 8  # バッファテキストの累計文字数
