"""エンティティワーカー(スタブ — 手順4で実装)。

finalテキストをバッファし、一定量(秒数または文字数)ごとに非同期で
抽出 → 重複排除 → 情報取得 → entityイベント発行を行う。
字幕パイプラインをブロックしない(add_finalは即座に戻る)。
"""
from collections.abc import Awaitable, Callable

from app.entity.base import EntityExtractor, EntityInfoProvider
from app.ws.messages import ServerEvent

EventSink = Callable[[ServerEvent], Awaitable[None]]

DEFAULT_BUFFER_SECONDS = 30.0
DEFAULT_BUFFER_CHARS = 600


def normalize_name(name: str) -> str:
    """重複排除用の正規化キー(原語name基準。小文字化・空白正規化・末尾記号除去)。"""
    raise NotImplementedError


class EntityWorker:
    """状態: テキストバッファ、既出集合(正規化した原語name)、連続失敗フラグ。

    - バッファが buffer_seconds(音声時間)または buffer_chars に達したら
      1バッチとして抽出タスクを起動(1バッチ=LLM1呼び出し。空では呼ばない)
    - 抽出失敗: バッチ破棄 + entity_failed(連続失敗は1回のみ通知。成功でリセット)
    - 情報取得失敗: 当該エンティティをスキップ + entity_failed(同上の抑制に従う)
    - flush(): 残バッファを処理し、実行中タスクの完了を待つ(stop時用)
    """

    def __init__(
        self,
        extractor: EntityExtractor,
        info_provider: EntityInfoProvider,
        emit: EventSink,
        buffer_seconds: float = DEFAULT_BUFFER_SECONDS,
        buffer_chars: int = DEFAULT_BUFFER_CHARS,
    ) -> None:
        raise NotImplementedError

    def add_final(self, text: str, start: float, end: float) -> None:
        """final確定した英語テキストを投入する(非ブロッキング)。"""
        raise NotImplementedError

    async def flush(self) -> None:
        raise NotImplementedError
