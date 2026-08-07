"""音声リングバッファ。"""


class RingBuffer:
    """バイト列のリングバッファ。容量超過時は最古のデータから捨てる。"""

    def __init__(self, capacity: int) -> None:
        if capacity <= 0:
            raise ValueError("capacity must be positive")
        self._capacity = capacity
        self._buf = bytearray()

    def __len__(self) -> int:
        return len(self._buf)

    def append(self, data: bytes) -> None:
        self._buf.extend(data)
        overflow = len(self._buf) - self._capacity
        if overflow > 0:
            del self._buf[:overflow]

    def pop(self, n: int) -> bytes:
        """先頭から最大 n バイト取り出す。不足時はある分だけ返す。"""
        n = min(n, len(self._buf))
        out = bytes(self._buf[:n])
        del self._buf[:n]
        return out

    def clear(self) -> None:
        self._buf.clear()
