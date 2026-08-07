"""WebSocketメッセージスキーマ(interfaces.md §1.2〜1.3)。

フロントエンドのTypeScript型(スライス②で生成)と1:1対応させる。
"""
from typing import Annotated, Literal, Union

from pydantic import BaseModel, Field, TypeAdapter, model_validator

# ---------------------------------------------------------------------------
# 上り(クライアント → サーバー): 制御メッセージ
# ---------------------------------------------------------------------------


class StartMessage(BaseModel):
    """キャプチャ開始。音声フォーマットは16kHz・モノラル・PCM16に固定。"""

    type: Literal["start"]
    sample_rate: Literal[16000]
    channels: Literal[1]
    format: Literal["pcm16"]


class StopMessage(BaseModel):
    type: Literal["stop"]


ControlMessage = Annotated[
    Union[StartMessage, StopMessage], Field(discriminator="type")
]

_control_adapter: TypeAdapter[ControlMessage] = TypeAdapter(ControlMessage)


def parse_control_message(raw: str | bytes) -> StartMessage | StopMessage:
    """テキストフレームのJSONを制御メッセージとして検証・変換する。"""
    return _control_adapter.validate_json(raw)


# ---------------------------------------------------------------------------
# 下り(サーバー → クライアント): イベント
# ---------------------------------------------------------------------------


class TranscriptEvent(BaseModel):
    type: Literal["transcript"] = "transcript"
    id: str = Field(pattern=r"^seg-\d+$")
    state: Literal["interim", "final"]
    en: str
    ja: str | None = None
    start: float = Field(ge=0)
    end: float = Field(ge=0)

    @model_validator(mode="after")
    def _validate(self) -> "TranscriptEvent":
        # ja はfinal時のみ非null(final でも翻訳失敗時は null を許容)
        if self.state == "interim" and self.ja is not None:
            raise ValueError("ja must be null while state is interim")
        if self.end < self.start:
            raise ValueError("end must be >= start")
        return self


class SourceRef(BaseModel):
    title: str
    url: str


class EntityEvent(BaseModel):
    """スライス④で発火。①ではスキーマ定義のみ。"""

    type: Literal["entity"] = "entity"
    id: str = Field(pattern=r"^ent-\d+$")
    name: str = Field(min_length=1)
    kind: str = Field(min_length=1)  # person / organization / topic(④で確定)
    summary_ja: str
    sources: list[SourceRef]
    first_mentioned_at: float = Field(ge=0)


ErrorCode = Literal["asr_failed", "translate_failed", "quota_warning", "busy"]


class ErrorEvent(BaseModel):
    type: Literal["error"] = "error"
    code: ErrorCode
    message: str
    recoverable: bool


ServerEvent = Union[TranscriptEvent, EntityEvent, ErrorEvent]
