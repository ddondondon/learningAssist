"""エンティティ抽出実装の選択ロジック。

interfaces.md §5: `EXTRACTOR=claude|fake`。規則はTRANSLATORと同じ:
未指定時は `ANTHROPIC_API_KEY` があれば claude、なければ fake(起動時警告)。
claude明示+キーなしは起動時ValueError(フェイルファスト)。
"""
from typing import Literal

ExtractorChoice = Literal["claude", "fake"]


def resolve_extractor(
    setting: str | None, api_key: str | None
) -> tuple[ExtractorChoice, bool]:
    """(選択結果, 警告を出すべきか) を返す。"""
    if setting is None:
        if api_key:
            return ("claude", False)
        return ("fake", True)
    if setting == "claude":
        if not api_key:
            raise ValueError(
                "EXTRACTOR=claude が指定されていますが ANTHROPIC_API_KEY が未設定です"
            )
        return ("claude", False)
    if setting == "fake":
        return ("fake", False)
    raise ValueError(f"EXTRACTOR の値が不正です: {setting!r}(claude | fake)")
