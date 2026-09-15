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
  /** 属するセッション番号。セッションをまたぐID衝突時の誤差し替え防止用 */
  session: number;
  state: TranscriptState;
  en: string;
  ja: string | null;
  /** セグメントstart秒(タイムスタンプ表示用。セッション内の0秒起点) */
  start: number;
}

export interface ErrorLine {
  kind: "error";
  code: ErrorCode;
  message: string;
}

/** 停止→再開の区切り行(「一時停止」表示。ui-design.md §6) */
export interface DividerLine {
  kind: "divider";
}

export type SubtitleLine = TranscriptLine | ErrorLine | DividerLine;

export interface SubtitleState {
  lines: SubtitleLine[];
  /** recoverable=false のerrorを受信したらtrue(画面状態をerrorへ遷移させる) */
  fatal: boolean;
  /** 現在のセッション番号(開始〜停止で1セッション。開始のたびに増える) */
  session: number;
  /**
   * 現セッションのタイムスタンプ換算オフセット秒(前セッションまでの累計)。
   * バックエンドのstart/endはセッション内0秒起点のため、表示時に加算する(ui-design.md §6)
   */
  timeOffset: number;
}

export const MAX_LINES_DEFAULT = 200;

export const INITIAL_SUBTITLE_STATE: SubtitleState = {
  lines: [],
  fatal: false,
  session: 1,
  timeOffset: 0,
};

/**
 * キャプチャ(再)開始時の状態遷移。
 * - セッション番号を進め、fatalを解除する
 * - 既存の字幕が残っている場合は「一時停止」区切り行を挿入する
 * - timeOffsetSeconds(前セッションまでの累計秒)をタイムスタンプ換算用に設定する
 */
export function startNewSession(
  state: SubtitleState,
  timeOffsetSeconds: number = 0,
): SubtitleState {
  const lines: SubtitleLine[] =
    state.lines.length > 0 ? [...state.lines, { kind: "divider" }] : state.lines;
  return {
    lines,
    fatal: false,
    session: state.session + 1,
    timeOffset: timeOffsetSeconds,
  };
}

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
        session: state.session,
        state: event.state,
        en: event.en,
        ja: event.ja,
        start: event.start + state.timeOffset, // 累計キャプチャ時間へ換算(ui-design.md B-4)
      };
      const index = state.lines.findIndex(
        (l) =>
          l.kind === "transcript" &&
          l.id === event.id &&
          l.session === state.session, // 差し替えは同一セッション内のみ(ui-design.md §6)
      );
      let lines: SubtitleLine[];
      if (index >= 0) {
        lines = state.lines.slice();
        lines[index] = line; // 同一セグメントIDは同じ位置で差し替え
      } else {
        lines = [...state.lines, line];
      }
      return { ...state, lines: capLines(lines, maxLines) };
    }
    case "error": {
      if (event.code === "entity_failed") {
        return state; // カード欄側で扱う(ui-design.md C-7。字幕には出さない)
      }
      const lines: SubtitleLine[] = [
        ...state.lines,
        { kind: "error", code: event.code, message: event.message },
      ];
      return {
        ...state,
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
