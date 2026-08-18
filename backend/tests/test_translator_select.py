"""翻訳実装の選択ロジック(interfaces.md §5 TRANSLATOR)。"""
import pytest

from app.translate.select import resolve_translator


def test_explicit_deepl_with_key() -> None:
    assert resolve_translator("deepl", "key") == ("deepl", False)


def test_default_with_key_is_deepl() -> None:
    assert resolve_translator(None, "key") == ("deepl", False)


def test_default_without_key_falls_back_to_fake_with_warning() -> None:
    assert resolve_translator(None, None) == ("fake", True)


def test_explicit_fake_no_warning() -> None:
    assert resolve_translator("fake", "key") == ("fake", False)
    assert resolve_translator("fake", None) == ("fake", False)


def test_explicit_deepl_without_key_raises() -> None:
    with pytest.raises(ValueError):
        resolve_translator("deepl", None)


def test_unknown_setting_raises() -> None:
    with pytest.raises(ValueError):
        resolve_translator("google", "key")
