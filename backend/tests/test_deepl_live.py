"""DeepL実接続テスト(test-plan.md §3)。

`DEEPL_API_KEY` がある場合のみローカルで実行する(`pytest -m deepl`)。
未設定ならskip。CI除外。無料枠を浪費しないよう最小文字数で行う。
"""
import os
from pathlib import Path

import pytest

pytestmark = pytest.mark.deepl

LIVE_TEXT = "Good morning."  # 最小限の文字数


def load_api_key() -> str | None:
    key = os.getenv("DEEPL_API_KEY")
    if key:
        return key
    env_path = Path(__file__).resolve().parents[1] / ".env"
    if env_path.exists():
        for line in env_path.read_text().splitlines():
            line = line.strip()
            if line.startswith("DEEPL_API_KEY=") and line.split("=", 1)[1]:
                return line.split("=", 1)[1]
    return None


async def test_live_translate_and_usage() -> None:
    key = load_api_key()
    if not key:
        pytest.skip("DEEPL_API_KEY not set")
    from app.translate.deepl import DeepLTranslator

    translator = DeepLTranslator(api_key=key)
    try:
        result = await translator.translate(LIVE_TEXT)
        assert result != ""  # 内容の完全一致は求めない(テスト計画の方針)
        assert result != "[JA]" + LIVE_TEXT  # Fakeでないこと
        assert translator.chars_used == len(LIVE_TEXT)

        usage = await translator.get_usage()
        assert usage.character_limit > 0
        assert 0 <= usage.character_count <= usage.character_limit
    finally:
        await translator.aclose()
