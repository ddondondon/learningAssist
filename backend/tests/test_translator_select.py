"""翻訳実装の選択ロジック(interfaces.md §5 TRANSLATOR)。

設定の検証はサーバー起動時(create_app)に行う(フェイルファスト)。
翻訳係の実体化は従来どおりstart受信時の遅延解決。
"""
import pytest

from app.asr.fake import FakeASR
from app.main import create_app
from app.translate.fake import FakeTranslator
from app.translate.select import resolve_translator
from tests.test_segmenter import fake_detector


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


# --- 検証タイミング: 起動時フェイルファスト(create_appレベル) ---


def test_create_app_fails_fast_when_deepl_without_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """TRANSLATOR=deepl明示+キーなしは、start受信時ではなくcreate_app時点で失敗する。"""
    monkeypatch.setenv("TRANSLATOR", "deepl")
    monkeypatch.delenv("DEEPL_API_KEY", raising=False)
    with pytest.raises(ValueError):
        create_app()


def test_create_app_with_injected_translator_skips_env_validation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """翻訳係を注入するテスト構成では、環境変数の検証を行わない。"""
    monkeypatch.setenv("TRANSLATOR", "deepl")
    monkeypatch.delenv("DEEPL_API_KEY", raising=False)
    app = create_app(
        asr=FakeASR(), translator=FakeTranslator(), detector=fake_detector
    )
    assert app is not None
