"""翻訳実装の選択ロジック。

interfaces.md §5: `TRANSLATOR=deepl|fake`。未指定時は `DEEPL_API_KEY` があれば
deepl、なければ fake(この場合は起動時に警告ログを出す)。
設定の検証はサーバー起動時に行い(フェイルファスト)、実体化は遅延させる。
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
    if setting is None:
        if api_key:
            return ("deepl", False)
        return ("fake", True)
    if setting == "deepl":
        if not api_key:
            raise ValueError(
                "TRANSLATOR=deepl が指定されていますが DEEPL_API_KEY が未設定です"
            )
        return ("deepl", False)
    if setting == "fake":
        return ("fake", False)
    raise ValueError(f"TRANSLATOR の値が不正です: {setting!r}(deepl | fake)")
