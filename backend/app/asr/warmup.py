"""ASRウォームアップ(スタブ — 手順4で実装)。

サーバー起動時にダミー音声(無音1秒)で1回 transcribe を実行し、
モデルのロード・コンパイルを済ませる(初回セグメントの遅延解消)。
失敗しても起動は継続する(ログのみ)。
"""
from app.asr.base import ASREngine


async def warmup_asr(asr: ASREngine) -> None:
    raise NotImplementedError
