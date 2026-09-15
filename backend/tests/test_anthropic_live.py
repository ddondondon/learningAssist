"""Anthropic実接続テスト(test-plan.md §3)。

`ANTHROPIC_API_KEY` がある場合のみローカルで実行する(`pytest -m anthropic`)。
未設定ならskip。CI除外。費用を浪費しないよう最小の1呼び出しのみ。
"""
import os
from pathlib import Path

import pytest

pytestmark = pytest.mark.anthropic

LIVE_TEXT = "Federal Reserve Chair Jerome Powell spoke about interest rates on Tuesday."


def load_api_key() -> str | None:
    key = os.getenv("ANTHROPIC_API_KEY")
    if key:
        return key
    env_path = Path(__file__).resolve().parents[1] / ".env"
    if env_path.exists():
        for line in env_path.read_text().splitlines():
            line = line.strip()
            if line.startswith("ANTHROPIC_API_KEY=") and line.split("=", 1)[1]:
                return line.split("=", 1)[1]
    return None


async def test_live_extraction_returns_valid_entities() -> None:
    key = load_api_key()
    if not key:
        pytest.skip("ANTHROPIC_API_KEY not set")
    from app.entity.claude import ClaudeExtractor

    extractor = ClaudeExtractor(api_key=key)
    try:
        entities = await extractor.extract(LIVE_TEXT, known_names=["Donald Trump"])
        # 緩いアサーション(内容の完全一致は求めない)
        assert len(entities) >= 1
        names = [e.name for e in entities]
        assert any("Powell" in n for n in names)
        assert "Donald Trump" not in names  # 既出リストの抑止
        for e in entities:
            assert e.kind in ("person", "org", "topic")
            assert e.name_ja  # 非空(日本語名または原語)
        assert extractor.calls == 1
    finally:
        await extractor.aclose()
