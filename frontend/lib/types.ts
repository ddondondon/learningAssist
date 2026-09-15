/**
 * WebSocketメッセージ型定義。
 *
 * interfaces.md §1.2〜1.3 および backend/app/ws/messages.py のPydanticモデルと
 * 1:1対応で手書き管理する。スキーマ変更時は両側を必ず同時更新すること(CLAUDE.md規約)。
 */

// ---- 上り(クライアント → サーバー) ----

/** 対応元: messages.py StartMessage */
export interface StartMessage {
  type: "start";
  sample_rate: 16000;
  channels: 1;
  format: "pcm16";
}

/** 対応元: messages.py StopMessage */
export interface StopMessage {
  type: "stop";
}

/** 対応元: messages.py ControlMessage */
export type ControlMessage = StartMessage | StopMessage;

// ---- 下り(サーバー → クライアント) ----

/** 対応元: messages.py TranscriptEvent.state */
export type TranscriptState = "interim" | "final";

/** 対応元: messages.py TranscriptEvent */
export interface TranscriptEvent {
  type: "transcript";
  /** セグメントID(`seg-<連番>`)。この値をキーにinterim→finalを差し替える */
  id: string;
  state: TranscriptState;
  en: string;
  /** final時のみ非null(翻訳失敗時はfinalでもnull) */
  ja: string | null;
  /** セッション開始からの秒 */
  start: number;
  end: number;
}

/** 対応元: messages.py SourceRef */
export interface SourceRef {
  title: string;
  url: string;
}

/** 対応元: messages.py EntityEvent.kind(スライス④で確定) */
export type EntityKind = "person" | "org" | "topic";

/** 対応元: messages.py EntityEvent */
export interface EntityEvent {
  type: "entity";
  /** `ent-<連番>` */
  id: string;
  /** 原語名 */
  name: string;
  /** 日本語名(適切な日本語名がなければ原語のまま) */
  name_ja: string;
  kind: EntityKind;
  /** 情報なしカードの場合はnull */
  summary_ja: string | null;
  thumbnail_url: string | null;
  /** ④はWikipedia記事。情報なし時はnull */
  source: SourceRef | null;
  first_mentioned_at: number;
}

/** 対応元: messages.py ErrorCode */
export type ErrorCode =
  | "asr_failed"
  | "translate_failed"
  | "quota_warning"
  | "busy"
  | "entity_failed";

/** 対応元: messages.py ErrorEvent */
export interface ErrorEvent {
  type: "error";
  code: ErrorCode;
  message: string;
  recoverable: boolean;
}

/** 対応元: messages.py ServerEvent */
export type ServerEvent = TranscriptEvent | EntityEvent | ErrorEvent;
