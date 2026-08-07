"""文確定判定(スタブ — 手順5で実装)。

初期ルール(interfaces.md §3 (*)):
- セグメントが文末記号(. ! ?)で終わる
- 次セグメントが到着した(前のセグメントを確定)
- 無音が2秒継続した
"""


class SentenceFinalizer:
    def __init__(self, silence_timeout_s: float = 2.0) -> None:
        raise NotImplementedError

    def add(self, seg_id: str, text: str) -> list[str]:
        """ASR結果を登録し、確定させるべきセグメントIDのリストを返す。

        - 保留中のセグメントがあれば「次セグメント到着」ルールで確定する
        - text が文末記号で終わるなら当該セグメント自身も確定する
        """
        raise NotImplementedError

    def on_silence(self, duration_s: float) -> list[str]:
        """無音の継続を通知し、確定させるべきセグメントIDのリストを返す。"""
        raise NotImplementedError
