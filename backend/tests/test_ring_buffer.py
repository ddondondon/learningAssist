"""リングバッファ: 追記・切り出し・境界条件。"""
from app.pipeline.ring_buffer import RingBuffer


def test_append_then_pop_returns_same_bytes() -> None:
    buf = RingBuffer(capacity=100)
    buf.append(b"hello")
    assert len(buf) == 5
    assert buf.pop(5) == b"hello"
    assert len(buf) == 0


def test_pop_partial() -> None:
    buf = RingBuffer(capacity=100)
    buf.append(b"abcdef")
    assert buf.pop(2) == b"ab"
    assert buf.pop(2) == b"cd"
    assert len(buf) == 2


def test_pop_more_than_available_returns_all() -> None:
    buf = RingBuffer(capacity=100)
    buf.append(b"abc")
    assert buf.pop(10) == b"abc"
    assert len(buf) == 0


def test_pop_empty_returns_empty_bytes() -> None:
    buf = RingBuffer(capacity=100)
    assert buf.pop(4) == b""


def test_overflow_drops_oldest() -> None:
    buf = RingBuffer(capacity=10)
    buf.append(b"0123456789")  # 満杯
    buf.append(b"AB")  # 最古の2バイトが落ちる
    assert len(buf) == 10
    assert buf.pop(10) == b"23456789AB"


def test_overflow_with_append_larger_than_capacity() -> None:
    buf = RingBuffer(capacity=4)
    buf.append(b"abcdefgh")
    assert len(buf) == 4
    assert buf.pop(4) == b"efgh"


def test_clear() -> None:
    buf = RingBuffer(capacity=10)
    buf.append(b"abc")
    buf.clear()
    assert len(buf) == 0
    assert buf.pop(3) == b""


def test_interleaved_append_pop_across_wraparound() -> None:
    buf = RingBuffer(capacity=8)
    buf.append(b"1234")
    assert buf.pop(2) == b"12"
    buf.append(b"5678")  # 書き込み位置が折り返す
    assert len(buf) == 6
    assert buf.pop(6) == b"345678"
