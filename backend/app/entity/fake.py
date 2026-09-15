"""テスト用Fake実装(スタブ — 手順4で実装)。"""
from collections.abc import Sequence

from app.entity.base import EntityInfo, ExtractedEntity


class FakeExtractor:
    """固定シナリオ(エンティティリストまたは例外)を順に返すFake。

    scriptを使い切った後(および既定)は空リストを返す
    (本番のEXTRACTOR=fake構成は「カードなしで従来どおり動く」ため)。
    known_namesに含まれるエンティティはシナリオから除外して返す。
    呼び出し履歴を calls(text, known_names) に記録する。
    """

    def __init__(
        self, script: Sequence[list[ExtractedEntity] | Exception] = ()
    ) -> None:
        raise NotImplementedError

    async def extract(
        self, text: str, known_names: Sequence[str]
    ) -> list[ExtractedEntity]:
        raise NotImplementedError


class FakeInfoProvider:
    """name(原語)→EntityInfo のマッピングで応えるFake。

    未登録の名前は NO_INFO。fail_names に含まれる名前は LookupError_ を送出。
    """

    def __init__(
        self,
        infos: dict[str, EntityInfo] | None = None,
        fail_names: Sequence[str] = (),
    ) -> None:
        raise NotImplementedError

    async def lookup(self, entity: ExtractedEntity) -> EntityInfo:
        raise NotImplementedError
