"""音声リングバッファ(スタブ — 手順5で実装)。"""


class RingBuffer:
    """バイト列のリングバッファ。容量超過時は最古のデータから捨てる。"""

    def __init__(self, capacity: int) -> None:
        raise NotImplementedError

    def __len__(self) -> int:
        raise NotImplementedError

    def append(self, data: bytes) -> None:
        raise NotImplementedError

    def pop(self, n: int) -> bytes:
        """先頭から最大 n バイト取り出す。不足時はある分だけ返す。"""
        raise NotImplementedError

    def clear(self) -> None:
        raise NotImplementedError
