"""エンティティ抽出実装の選択ロジック(TRANSLATORと同じ規則。interfaces.md §5)。"""
import pytest

from app.asr.fake import FakeASR
from app.entity.fake import FakeExtractor, FakeInfoProvider
from app.entity.select import resolve_extractor
from app.main import create_app
from app.translate.fake import FakeTranslator
from tests.test_segmenter import fake_detector


def test_explicit_claude_with_key() -> None:
    assert resolve_extractor("claude", "key") == ("claude", False)


def test_default_with_key_is_claude() -> None:
    assert resolve_extractor(None, "key") == ("claude", False)


def test_default_without_key_falls_back_to_fake_with_warning() -> None:
    assert resolve_extractor(None, None) == ("fake", True)


def test_explicit_fake_no_warning() -> None:
    assert resolve_extractor("fake", "key") == ("fake", False)
    assert resolve_extractor("fake", None) == ("fake", False)


def test_explicit_claude_without_key_raises() -> None:
    with pytest.raises(ValueError):
        resolve_extractor("claude", None)


def test_unknown_setting_raises() -> None:
    with pytest.raises(ValueError):
        resolve_extractor("gpt", "key")


def test_create_app_fails_fast_when_claude_without_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("EXTRACTOR", "claude")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(ValueError):
        create_app()


def test_create_app_with_injected_extractor_skips_env_validation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("EXTRACTOR", "claude")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    app = create_app(
        asr=FakeASR(),
        translator=FakeTranslator(),
        detector=fake_detector,
        extractor=FakeExtractor(),
        info_provider=FakeInfoProvider(),
    )
    assert app is not None
