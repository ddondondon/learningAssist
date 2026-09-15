"""Anthropic API(Haiku系)によるエンティティ抽出。

- 公式 anthropic SDK を使用。テストでは http_client(httpx transport)注入でモック
- 構造化出力(output_config.format)でスキーマ準拠JSONを受け取り、厳格に検品する
- 不正応答は ExtractionError(該当バッチ破棄。リトライしない。SDKの自動リトライも
  無効化: max_retries=0)
- コスト可視化: 呼び出し回数・入力文字数を保持し、セッション停止時に集計ログを出す
"""
import json
import logging
from collections.abc import Sequence
from typing import Any

import anthropic

from app.entity.base import EntityKind, ExtractedEntity, ExtractionError

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "claude-haiku-4-5"
VALID_KINDS: frozenset[str] = frozenset(["person", "org", "topic"])

OUTPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "entities": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "name_ja": {"type": "string"},
                    "kind": {"type": "string", "enum": ["person", "org", "topic"]},
                },
                "required": ["name", "name_ja", "kind"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["entities"],
    "additionalProperties": False,
}

PROMPT_TEMPLATE = """英語ニュースの字幕テキストから、新出の固有名詞(人物・組織・トピック)を抽出してください。

ルール:
- name: 原語(英語)の名前
- name_ja: 一般に使われる日本語名(Wikipedia日本語版の記事名に相当するもの)。適切な日本語名が存在しない場合は原語をそのまま入れること(不自然なカタカナ創作をしない)
- kind: person / org / topic のいずれか
- 一般的すぎる語や代名詞は含めない
- 既出リストにあるエンティティは出力しないこと: {known}

テキスト:
{text}"""


class ClaudeExtractor:
    def __init__(
        self,
        api_key: str,
        model: str = DEFAULT_MODEL,
        http_client: Any | None = None,  # テスト用: httpx.AsyncClient(MockTransport)
    ) -> None:
        self._client = anthropic.AsyncAnthropic(
            api_key=api_key, http_client=http_client, max_retries=0
        )
        self._model = model
        self._calls = 0
        self._input_chars = 0

    async def extract(
        self, text: str, known_names: Sequence[str]
    ) -> list[ExtractedEntity]:
        prompt = PROMPT_TEMPLATE.format(
            known=json.dumps(list(known_names), ensure_ascii=False), text=text
        )
        self._calls += 1
        self._input_chars += len(text)
        try:
            response = await self._client.messages.create(
                model=self._model,
                max_tokens=1024,
                output_config={"format": {"type": "json_schema", "schema": OUTPUT_SCHEMA}},
                messages=[{"role": "user", "content": prompt}],
            )
        except anthropic.APIError as exc:
            raise ExtractionError(f"Anthropic API failed: {exc}") from exc
        logger.info(
            "entity extraction call #%d: input=%d chars, tokens in=%d out=%d",
            self._calls,
            len(text),
            response.usage.input_tokens,
            response.usage.output_tokens,
        )
        text_block = next((b.text for b in response.content if b.type == "text"), None)
        if text_block is None:
            raise ExtractionError("no text block in response")
        return _parse_entities(text_block)

    @property
    def calls(self) -> int:
        return self._calls

    @property
    def input_chars(self) -> int:
        return self._input_chars

    async def aclose(self) -> None:
        await self._client.close()


def _parse_entities(raw: str) -> list[ExtractedEntity]:
    """LLM出力を厳格に検品する。不正ならExtractionError(バッチ破棄)。"""
    try:
        data = json.loads(raw)
    except ValueError as exc:
        raise ExtractionError(f"invalid JSON from extractor: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("entities"), list):
        raise ExtractionError("unexpected extractor payload shape")
    entities: list[ExtractedEntity] = []
    for item in data["entities"]:
        if not isinstance(item, dict):
            raise ExtractionError("entity item is not an object")
        name = item.get("name")
        name_ja = item.get("name_ja")
        kind = item.get("kind")
        if (
            not isinstance(name, str)
            or not name.strip()
            or not isinstance(name_ja, str)
            or not name_ja.strip()
            or kind not in VALID_KINDS
        ):
            raise ExtractionError(f"invalid entity item: {item!r}")
        entities.append(
            ExtractedEntity(name=name.strip(), name_ja=name_ja.strip(), kind=kind)  # type: ignore[arg-type]
        )
    return entities
