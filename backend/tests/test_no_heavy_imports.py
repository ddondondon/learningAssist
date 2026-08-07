"""CI互換性の担保: ユニットテスト実行で重量級依存がimportされないこと。

mlx-whisperはmacOS専用、silero-vadはtorch依存のため、Fakeベースの
ユニットテストがこれらのimportなしで動く構造を守る(承認条件1)。
"""
import sys

import app.main
import app.pipeline.pipeline  # noqa: F401


def test_mlx_whisper_not_imported() -> None:
    assert "mlx_whisper" not in sys.modules


def test_torch_and_silero_not_imported() -> None:
    assert "torch" not in sys.modules
    assert "silero_vad" not in sys.modules


def test_app_module_importable_without_local_extras() -> None:
    # モジュールimport時にcreate_app()が走っても遅延importは評価されない
    assert app.main.app is not None
