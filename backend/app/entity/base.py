"""エンティティ抽出・情報取得の抽象インターフェース(interfaces.md §2、スライス④)。

エンティティワーカーはこのIFのみに依存する。具象実装(Anthropic SDK、
Wikipedia API)を直接importしない。
"""
from dataclasses import dataclass
from typing import Literal, Protocol, Sequence

EntityKind = Literal["person", "org", "topic"]


@dataclass(frozen=True)
class ExtractedEntity:
    """LLM抽出結果。name_jaは適切な日本語名がなければ原語のまま(interfaces.md)。"""

    name: str
    name_ja: str
    kind: EntityKind


@dataclass(frozen=True)
class EntityInfo:
    """情報取得結果。「情報なし」の場合は全フィールドNone(カード自体は発行する)。"""

    summary_ja: str | None
    thumbnail_url: str | None
    source_title: str | None
    source_url: str | None

    @property
    def is_empty(self) -> bool:
        return self.summary_ja is None and self.source_url is None


NO_INFO = EntityInfo(None, None, None, None)


class ExtractionError(RuntimeError):
    """抽出失敗(API・不正応答)。該当バッチは破棄される。"""


class LookupError_(RuntimeError):
    """情報取得失敗(ネットワーク等。404は失敗ではなくNO_INFO)。"""


class EntityExtractor(Protocol):
    async def extract(
        self, text: str, known_names: Sequence[str]
    ) -> list[ExtractedEntity]:
        """finalテキストのバッチから新出エンティティを抽出する。

        known_names(原語ベースの既出リスト)にあるものは再抽出しない。
        不正応答は ExtractionError を送出する。
        """
        ...


class EntityInfoProvider(Protocol):
    async def lookup(self, entity: ExtractedEntity) -> EntityInfo:
        """エンティティの要約・サムネイル・記事URLを取得する。

        見つからない場合は NO_INFO を返す(例外にしない)。
        通信失敗等は LookupError_ を送出する。
        """
        ...
