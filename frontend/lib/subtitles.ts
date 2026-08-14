/**
 * イベント受信→画面状態への変換ロジック(スタブ — 手順5で実装)。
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
  void state;
  void event;
  void maxLines;
  throw new Error("not implemented");
}

/** 秒を mm:ss 形式にする(例: 65.4 → "01:05")。 */
export function formatTime(seconds: number): string {
  void seconds;
  throw new Error("not implemented");
}
