"""テスト用Fake実装。"""
from collections.abc import Sequence

from app.entity.base import NO_INFO, EntityInfo, ExtractedEntity, LookupError_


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
        self._script: list[list[ExtractedEntity] | Exception] = list(script)
        self.calls: list[tuple[str, list[str]]] = []

    async def extract(
        self, text: str, known_names: Sequence[str]
    ) -> list[ExtractedEntity]:
        self.calls.append((text, list(known_names)))
        item: list[ExtractedEntity] | Exception = (
            self._script.pop(0) if self._script else []
        )
        if isinstance(item, Exception):
            raise item
        known = set(known_names)
        return [e for e in item if e.name not in known]


class FakeInfoProvider:
    """name(原語)→EntityInfo のマッピングで応えるFake。

    未登録の名前は NO_INFO。fail_names に含まれる名前は LookupError_ を送出。
    """

    def __init__(
        self,
        infos: dict[str, EntityInfo] | None = None,
        fail_names: Sequence[str] = (),
    ) -> None:
        self._infos = dict(infos or {})
        self._fail_names = set(fail_names)
        self.calls: list[str] = []

    async def lookup(self, entity: ExtractedEntity) -> EntityInfo:
        self.calls.append(entity.name)
        if entity.name in self._fail_names:
            raise LookupError_(f"lookup failed: {entity.name}")
        return self._infos.get(entity.name, NO_INFO)
