"""FastAPIエントリポイント(スタブ — 手順5で実装)。"""
from typing import Any

from fastapi import FastAPI


def create_app(**overrides: Any) -> FastAPI:
    """アプリを生成する。テスト時はFake実装を注入できるようにする(DI方式は要承認)。"""
    raise NotImplementedError
