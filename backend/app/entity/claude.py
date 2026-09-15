"""Anthropic API(Haiku系)によるエンティティ抽出(スタブ — 手順4で実装)。

- 公式 anthropic SDK を使用。テストでは http_client(httpx transport)注入でモック
- 構造化出力(output_config.format)でスキーマ準拠JSONを受け取り、厳格に検品する
- 不正応答は ExtractionError(該当バッチ破棄。リトライしない)
- コスト可視化: 呼び出し回数・入力文字数を保持し、セッション停止時に集計ログを出す
"""
from collections.abc import Sequence
from typing import Any

from app.entity.base import ExtractedEntity

DEFAULT_MODEL = "claude-haiku-4-5"


class ClaudeExtractor:
    def __init__(
        self,
        api_key: str,
        model: str = DEFAULT_MODEL,
        http_client: Any | None = None,  # テスト用: httpx.AsyncClient(MockTransport)
    ) -> None:
        raise NotImplementedError

    async def extract(
        self, text: str, known_names: Sequence[str]
    ) -> list[ExtractedEntity]:
        raise NotImplementedError

    @property
    def calls(self) -> int:
        """累計呼び出し回数(コスト可視化用)。"""
        raise NotImplementedError

    @property
    def input_chars(self) -> int:
        """累計入力文字数(バッファテキスト分。コスト可視化用)。"""
        raise NotImplementedError

    async def aclose(self) -> None:
        raise NotImplementedError
