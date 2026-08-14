/**
 * サーバーイベントの受信JSONの検証・変換。
 */
import type {
  EntityEvent,
  ErrorCode,
  ErrorEvent,
  ServerEvent,
  SourceRef,
  TranscriptEvent,
} from "./types";

const ERROR_CODES: readonly ErrorCode[] = [
  "asr_failed",
  "translate_failed",
  "quota_warning",
  "busy",
];

/**
 * 受信テキストフレームを ServerEvent として検証する。
 * JSONとして不正、type不明、必須フィールド欠落の場合は null を返す
 * (不正イベントは無視し、UIを壊さない方針)。
 */
export function parseServerEvent(raw: string): ServerEvent | null {
  let data: unknown;
  try {
    data = JSON.parse(raw);
  } catch {
    return null;
  }
  if (typeof data !== "object" || data === null) {
    return null;
  }
  const obj = data as Record<string, unknown>;
  switch (obj.type) {
    case "transcript":
      return parseTranscript(obj);
    case "error":
      return parseError(obj);
    case "entity":
      return parseEntity(obj);
    default:
      return null;
  }
}

function parseTranscript(obj: Record<string, unknown>): TranscriptEvent | null {
  if (
    typeof obj.id === "string" &&
    (obj.state === "interim" || obj.state === "final") &&
    typeof obj.en === "string" &&
    (obj.ja === null || typeof obj.ja === "string") &&
    typeof obj.start === "number" &&
    typeof obj.end === "number"
  ) {
    return {
      type: "transcript",
      id: obj.id,
      state: obj.state,
      en: obj.en,
      ja: obj.ja,
      start: obj.start,
      end: obj.end,
    };
  }
  return null;
}

function parseError(obj: Record<string, unknown>): ErrorEvent | null {
  if (
    ERROR_CODES.includes(obj.code as ErrorCode) &&
    typeof obj.message === "string" &&
    typeof obj.recoverable === "boolean"
  ) {
    return {
      type: "error",
      code: obj.code as ErrorCode,
      message: obj.message,
      recoverable: obj.recoverable,
    };
  }
  return null;
}

function parseEntity(obj: Record<string, unknown>): EntityEvent | null {
  if (
    typeof obj.id === "string" &&
    typeof obj.name === "string" &&
    typeof obj.kind === "string" &&
    typeof obj.summary_ja === "string" &&
    Array.isArray(obj.sources) &&
    obj.sources.every(isSourceRef) &&
    typeof obj.first_mentioned_at === "number"
  ) {
    return {
      type: "entity",
      id: obj.id,
      name: obj.name,
      kind: obj.kind,
      summary_ja: obj.summary_ja,
      sources: obj.sources,
      first_mentioned_at: obj.first_mentioned_at,
    };
  }
  return null;
}

function isSourceRef(value: unknown): value is SourceRef {
  return (
    typeof value === "object" &&
    value !== null &&
    typeof (value as Record<string, unknown>).title === "string" &&
    typeof (value as Record<string, unknown>).url === "string"
  );
}
