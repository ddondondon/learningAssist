/**
 * イベント受信→画面状態への変換ロジック。
 *
 * ui-design.md §4-B / §6 の表示規則:
 * - interim行はfinal受信時に同一セグメントIDで差し替え
 * - errorイベントはストリーム内にインライン表示。recoverable=falseはfatal扱い
 * - 字幕は最大行数(デフォルト200)を超えたら古い行から破棄
 */
import type { ErrorCode, ServerEvent, TranscriptState } from "./types";

export interface TranscriptLine {
  kind: "transcript";
  id: string;
  state: TranscriptState;
  en: string;
  ja: string | null;
  /** セグメントstart秒(タイムスタンプ表示用) */
  start: number;
}

export interface ErrorLine {
  kind: "error";
  code: ErrorCode;
  message: string;
}

export type SubtitleLine = TranscriptLine | ErrorLine;

export interface SubtitleState {
  lines: SubtitleLine[];
  /** recoverable=false のerrorを受信したらtrue(画面状態をerrorへ遷移させる) */
  fatal: boolean;
}

export const MAX_LINES_DEFAULT = 200;

export const INITIAL_SUBTITLE_STATE: SubtitleState = { lines: [], fatal: false };

/**
 * サーバーイベントを適用した新しい状態を返す(元の状態は変更しない)。
 * entityイベントはスライス②では無視する。
 */
export function applyServerEvent(
  state: SubtitleState,
  event: ServerEvent,
  maxLines: number = MAX_LINES_DEFAULT,
): SubtitleState {
  switch (event.type) {
    case "transcript": {
      const line: TranscriptLine = {
        kind: "transcript",
        id: event.id,
        state: event.state,
        en: event.en,
        ja: event.ja,
        start: event.start,
      };
      const index = state.lines.findIndex(
        (l) => l.kind === "transcript" && l.id === event.id,
      );
      let lines: SubtitleLine[];
      if (index >= 0) {
        lines = state.lines.slice();
        lines[index] = line; // 同一セグメントIDは同じ位置で差し替え
      } else {
        lines = [...state.lines, line];
      }
      return { lines: capLines(lines, maxLines), fatal: state.fatal };
    }
    case "error": {
      const lines: SubtitleLine[] = [
        ...state.lines,
        { kind: "error", code: event.code, message: event.message },
      ];
      return {
        lines: capLines(lines, maxLines),
        fatal: state.fatal || !event.recoverable,
      };
    }
    case "entity":
      return state; // スライス④で実装
  }
}

function capLines(lines: SubtitleLine[], maxLines: number): SubtitleLine[] {
  return lines.length > maxLines ? lines.slice(lines.length - maxLines) : lines;
}

/** 秒を mm:ss 形式にする(例: 65.4 → "01:05")。 */
export function formatTime(seconds: number): string {
  const total = Math.floor(seconds);
  const mm = Math.floor(total / 60);
  const ss = total % 60;
  return `${String(mm).padStart(2, "0")}:${String(ss).padStart(2, "0")}`;
}
