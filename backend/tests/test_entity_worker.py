"""エンティティワーカー: バッファ駆動・重複排除・非ブロッキング・entity_failed。

test-plan.md §2 スライス④(a)。FakeExtractor / FakeInfoProvider を使用。
"""
import asyncio

import pytest

from app.entity.base import EntityInfo, ExtractedEntity, LookupError_
from app.entity.fake import FakeExtractor, FakeInfoProvider
from app.entity.worker import EntityWorker, normalize_name
from app.ws.messages import EntityEvent, ErrorEvent, ServerEvent

WAIT_TIMEOUT = 2.0

POWELL = ExtractedEntity(name="Jerome Powell", name_ja="ジェローム・パウエル", kind="person")
POWELL_VARIANT = ExtractedEntity(name="jerome powell", name_ja="ジェロム・パウエル", kind="person")
OPENAI = ExtractedEntity(name="OpenAI", name_ja="OpenAI", kind="org")

POWELL_INFO = EntityInfo(
    summary_ja="FRB議長。",
    thumbnail_url="https://upload.wikimedia.org/powell.jpg",
    source_title="Wikipedia",
    source_url="https://ja.wikipedia.org/wiki/ジェローム・パウエル",
)


class Collector:
    def __init__(self) -> None:
        self.events: list[ServerEvent] = []

    async def __call__(self, event: ServerEvent) -> None:
        self.events.append(event)

    def entities(self) -> list[EntityEvent]:
        return [e for e in self.events if isinstance(e, EntityEvent)]

    def errors(self) -> list[ErrorEvent]:
        return [e for e in self.events if isinstance(e, ErrorEvent)]


def make_worker(
    extractor: FakeExtractor,
    provider: FakeInfoProvider | None = None,
    buffer_seconds: float = 30.0,
    buffer_chars: int = 600,
) -> tuple[EntityWorker, Collector]:
    sink = Collector()
    worker = EntityWorker(
        extractor=extractor,
        info_provider=provider or FakeInfoProvider({"Jerome Powell": POWELL_INFO}),
        emit=sink,
        buffer_seconds=buffer_seconds,
        buffer_chars=buffer_chars,
    )
    return worker, sink


async def drain() -> None:
    """create_taskされた抽出タスクに実行機会を与える。"""
    for _ in range(10):
        await asyncio.sleep(0)


# --- 正規化キー ---


def test_normalize_name_case_space_punct() -> None:
    assert normalize_name("Jerome Powell") == normalize_name("jerome  powell")
    assert normalize_name("OpenAI.") == normalize_name("openai")
    assert normalize_name(" Federal Reserve ") == normalize_name("federal reserve")


# --- バッファ駆動 ---


async def test_batch_triggered_by_buffer_seconds() -> None:
    extractor = FakeExtractor(script=[[POWELL]])
    worker, sink = make_worker(extractor, buffer_seconds=30.0, buffer_chars=100000)
    worker.add_final("First sentence.", 0.0, 10.0)
    await drain()
    assert extractor.calls == []  # まだ30秒に達していない
    worker.add_final("Second sentence.", 10.0, 31.0)  # 音声時間31秒に到達
    await drain()
    assert len(extractor.calls) == 1
    batch_text = extractor.calls[0][0]
    assert "First sentence." in batch_text and "Second sentence." in batch_text
    assert len(sink.entities()) == 1


async def test_batch_triggered_by_buffer_chars() -> None:
    extractor = FakeExtractor(script=[[POWELL]])
    worker, _ = make_worker(extractor, buffer_seconds=10000.0, buffer_chars=50)
    worker.add_final("x" * 60, 0.0, 1.0)  # 文字数閾値で発火
    await drain()
    assert len(extractor.calls) == 1


async def test_empty_buffer_does_not_call_extractor() -> None:
    extractor = FakeExtractor(script=[[POWELL]])
    worker, _ = make_worker(extractor)
    await worker.flush()  # 何も投入していない
    assert extractor.calls == []


async def test_flush_processes_remaining_buffer() -> None:
    extractor = FakeExtractor(script=[[POWELL]])
    worker, sink = make_worker(extractor)
    worker.add_final("Short text.", 0.0, 5.0)  # 閾値未満
    await worker.flush()
    assert len(extractor.calls) == 1
    assert len(sink.entities()) == 1


# --- 重複排除(原語nameの正規化キー) ---


async def test_same_entity_emitted_once_per_session() -> None:
    extractor = FakeExtractor(script=[[POWELL], [POWELL, OPENAI]])
    worker, sink = make_worker(extractor, buffer_chars=10)
    worker.add_final("batch one text", 0.0, 1.0)
    await drain()
    worker.add_final("batch two text", 1.0, 2.0)
    await worker.flush()
    names = [e.name for e in sink.entities()]
    assert names == ["Jerome Powell", "OpenAI"]  # Powellは2枚出ない


async def test_name_ja_variant_does_not_duplicate_card() -> None:
    """name_jaの揺れ(ジェローム/ジェロム)でも原語nameが同じなら1枚のみ。"""
    extractor = FakeExtractor(script=[[POWELL], [POWELL_VARIANT]])
    worker, sink = make_worker(extractor, buffer_chars=10)
    worker.add_final("batch one text", 0.0, 1.0)
    await drain()
    worker.add_final("batch two text", 1.0, 2.0)
    await worker.flush()
    assert len(sink.entities()) == 1


async def test_known_names_passed_to_extractor_in_original_language() -> None:
    extractor = FakeExtractor(script=[[POWELL], [OPENAI]])
    worker, _ = make_worker(extractor, buffer_chars=10)
    worker.add_final("batch one text", 0.0, 1.0)
    await drain()
    worker.add_final("batch two text", 1.0, 2.0)
    await worker.flush()
    first_known = list(extractor.calls[0][1])
    second_known = list(extractor.calls[1][1])
    assert first_known == []
    assert "Jerome Powell" in second_known  # 原語ベースで提示


# --- イベントスキーマ ---


async def test_entity_event_fields_and_sequential_ids() -> None:
    extractor = FakeExtractor(script=[[POWELL, OPENAI]])
    provider = FakeInfoProvider({"Jerome Powell": POWELL_INFO})  # OpenAIは情報なし
    worker, sink = make_worker(extractor, provider)
    worker.add_final("some text", 12.5, 20.0)
    await worker.flush()

    events = sink.entities()
    assert [e.id for e in events] == ["ent-1", "ent-2"]
    powell = events[0]
    assert powell.name == "Jerome Powell"
    assert powell.name_ja == "ジェローム・パウエル"
    assert powell.kind == "person"
    assert powell.summary_ja == "FRB議長。"
    assert powell.thumbnail_url == POWELL_INFO.thumbnail_url
    assert powell.source is not None and powell.source.url == POWELL_INFO.source_url
    assert powell.first_mentioned_at == 12.5  # バッチ先頭セグメントのstart

    no_info = events[1]  # 情報なしカード
    assert no_info.summary_ja is None
    assert no_info.thumbnail_url is None
    assert no_info.source is None


# --- 非ブロッキング(字幕非遅延の担保) ---


async def test_slow_extractor_does_not_block_add_final() -> None:
    gate = asyncio.Event()

    class GatedExtractor:
        def __init__(self) -> None:
            self.calls: list[tuple[str, list[str]]] = []

        async def extract(self, text, known_names):  # type: ignore[no-untyped-def]
            self.calls.append((text, list(known_names)))
            await gate.wait()
            return [POWELL]

    sink = Collector()
    worker = EntityWorker(
        extractor=GatedExtractor(),
        info_provider=FakeInfoProvider({"Jerome Powell": POWELL_INFO}),
        emit=sink,
        buffer_seconds=30.0,
        buffer_chars=10,
    )
    worker.add_final("this triggers a batch", 0.0, 1.0)  # 抽出はゲートで停止中
    await drain()
    # 抽出が終わらなくても後続のadd_finalは即座に完了する
    await asyncio.wait_for(
        asyncio.to_thread(worker.add_final, "more text arrives", 1.0, 2.0),
        timeout=WAIT_TIMEOUT,
    )
    assert sink.entities() == []
    gate.set()
    await asyncio.wait_for(worker.flush(), timeout=WAIT_TIMEOUT)
    assert len(sink.entities()) == 1


# --- entity_failed ---


async def test_extraction_error_discards_batch_and_emits_entity_failed() -> None:
    extractor = FakeExtractor(script=[RuntimeError("bad json"), [OPENAI]])
    worker, sink = make_worker(extractor, buffer_chars=10)
    worker.add_final("batch one text", 0.0, 1.0)
    await drain()
    errors = sink.errors()
    assert len(errors) == 1
    assert errors[0].code == "entity_failed"
    assert errors[0].recoverable is True
    # 破棄後も後続バッチは処理される
    worker.add_final("batch two text", 1.0, 2.0)
    await worker.flush()
    assert [e.name for e in sink.entities()] == ["OpenAI"]


async def test_consecutive_failures_notified_once() -> None:
    extractor = FakeExtractor(
        script=[RuntimeError("fail1"), RuntimeError("fail2"), [OPENAI], RuntimeError("fail3")]
    )
    worker, sink = make_worker(extractor, buffer_chars=10)
    for i in range(4):
        worker.add_final(f"batch {i} text!!", float(i), float(i) + 0.5)
        await drain()
    await worker.flush()
    # 連続失敗(1,2回目)は1回のみ通知。成功(3回目)でリセット後の失敗(4回目)は再通知
    assert len(sink.errors()) == 2


async def test_lookup_failure_skips_entity_and_emits_entity_failed() -> None:
    extractor = FakeExtractor(script=[[POWELL, OPENAI]])
    provider = FakeInfoProvider(
        {"Jerome Powell": POWELL_INFO}, fail_names=["OpenAI"]
    )
    worker, sink = make_worker(extractor, provider)
    worker.add_final("some text", 0.0, 1.0)
    await worker.flush()
    assert [e.name for e in sink.entities()] == ["Jerome Powell"]
    assert [e.code for e in sink.errors()] == ["entity_failed"]
