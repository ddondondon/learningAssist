"""翻訳実装の選択ロジック(スタブ — 手順4で実装)。

interfaces.md §5: `TRANSLATOR=deepl|fake`。未指定時は `DEEPL_API_KEY` があれば
deepl、なければ fake(この場合は起動時に警告ログを出す)。
"""
from typing import Literal

TranslatorChoice = Literal["deepl", "fake"]


def resolve_translator(
    setting: str | None, api_key: str | None
) -> tuple[TranslatorChoice, bool]:
    """(選択結果, 警告を出すべきか) を返す。

    - setting が "deepl" でキーなし → ValueError(設定ミスとして起動失敗)
    - setting が不正値 → ValueError
    - 警告は「暗黙のfakeフォールバック」(未指定+キーなし)の場合のみ True
    """
    raise NotImplementedError
