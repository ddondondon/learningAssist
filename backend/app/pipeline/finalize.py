"""文確定判定。

初期ルール(interfaces.md §3 (*)):
- セグメントが文末記号(. ! ?)で終わる
- 次セグメントが到着した(保留中の前セグメントを確定)
- 無音が2秒継続した
"""

SENTENCE_END_CHARS = (".", "!", "?")


class SentenceFinalizer:
    def __init__(self, silence_timeout_s: float = 2.0) -> None:
        self._silence_timeout_s = silence_timeout_s
        self._pending: str | None = None  # 確定待ちのセグメントID(高々1つ)

    @property
    def silence_timeout_s(self) -> float:
        return self._silence_timeout_s

    @property
    def pending_id(self) -> str | None:
        """確定待ちのセグメントID(なければNone)。タイマー駆動確定用。"""
        return self._pending

    def add(self, seg_id: str, text: str) -> list[str]:
        """ASR結果を登録し、確定させるべきセグメントIDのリストを返す。"""
        finalized: list[str] = []
        if self._pending is not None:
            finalized.append(self._pending)  # 次セグメント到着ルール
            self._pending = None
        if text.rstrip().endswith(SENTENCE_END_CHARS):
            finalized.append(seg_id)  # 文末記号ルール
        else:
            self._pending = seg_id
        return finalized

    def on_silence(self, duration_s: float) -> list[str]:
        """無音の継続を通知し、確定させるべきセグメントIDのリストを返す。"""
        if self._pending is not None and duration_s >= self._silence_timeout_s:
            finalized = [self._pending]
            self._pending = None
            return finalized
        return []
