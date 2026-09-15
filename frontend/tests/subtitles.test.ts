/** イベント受信→画面状態への変換ロジック(ui-design.md §4-B / §6)。 */
import { describe, expect, it } from "vitest";

import {
  INITIAL_SUBTITLE_STATE,
  applyServerEvent,
  formatTime,
  startNewSession,
  type SubtitleState,
} from "../lib/subtitles";
import type { ErrorEvent, TranscriptEvent } from "../lib/types";

function interim(id: string, en: string, start = 0): TranscriptEvent {
  return { type: "transcript", id, state: "interim", en, ja: null, start, end: start + 1 };
}

function final(id: string, en: string, ja: string | null = null, start = 0): TranscriptEvent {
  return { type: "transcript", id, state: "final", en, ja, start, end: start + 1 };
}

function error(code: ErrorEvent["code"], recoverable: boolean): ErrorEvent {
  return { type: "error", code, message: `${code} occurred`, recoverable };
}

describe("applyServerEvent: transcript", () => {
  it("interimは行として追加される", () => {
    const s = applyServerEvent(INITIAL_SUBTITLE_STATE, interim("seg-1", "Hello"));
    expect(s.lines).toHaveLength(1);
    expect(s.lines[0]).toMatchObject({ kind: "transcript", id: "seg-1", state: "interim", en: "Hello" });
  });

  it("同一IDのfinalはinterim行を同じ位置で差し替える", () => {
    let s = applyServerEvent(INITIAL_SUBTITLE_STATE, interim("seg-1", "Hello"));
    s = applyServerEvent(s, interim("seg-2", "World", 2));
    s = applyServerEvent(s, final("seg-1", "Hello.", "[JA]Hello."));
    expect(s.lines).toHaveLength(2);
    expect(s.lines[0]).toMatchObject({ id: "seg-1", state: "final", en: "Hello.", ja: "[JA]Hello." });
    expect(s.lines[1]).toMatchObject({ id: "seg-2", state: "interim" });
  });

  it("未知IDのfinalは末尾に追加される", () => {
    const s = applyServerEvent(INITIAL_SUBTITLE_STATE, final("seg-9", "Direct final.", "[JA]x"));
    expect(s.lines).toHaveLength(1);
    expect(s.lines[0]).toMatchObject({ id: "seg-9", state: "final" });
  });

  it("元の状態を変更しない(イミュータブル)", () => {
    const before = applyServerEvent(INITIAL_SUBTITLE_STATE, interim("seg-1", "Hello"));
    const linesBefore = before.lines.slice();
    applyServerEvent(before, final("seg-1", "Hello."));
    expect(before.lines).toEqual(linesBefore);
  });
});

describe("applyServerEvent: error", () => {
  it("errorはインライン行として追加される", () => {
    const s = applyServerEvent(INITIAL_SUBTITLE_STATE, error("asr_failed", true));
    expect(s.lines[0]).toMatchObject({ kind: "error", code: "asr_failed" });
    expect(s.fatal).toBe(false);
  });

  it("recoverable=false はfatalフラグを立てる", () => {
    const s = applyServerEvent(INITIAL_SUBTITLE_STATE, error("busy", false));
    expect(s.fatal).toBe(true);
  });

  it("fatalは後続イベントで解除されない", () => {
    let s = applyServerEvent(INITIAL_SUBTITLE_STATE, error("busy", false));
    s = applyServerEvent(s, interim("seg-1", "Hello"));
    expect(s.fatal).toBe(true);
  });

  it("entity_failedは字幕ストリームに表示しない(カード欄側で扱う。ui-design C-7)", () => {
    const s = applyServerEvent(INITIAL_SUBTITLE_STATE, error("entity_failed", true));
    expect(s).toEqual(INITIAL_SUBTITLE_STATE);
  });
});

describe("applyServerEvent: entity(スライス②では無視)", () => {
  it("entityイベントは状態を変えない", () => {
    const s = applyServerEvent(INITIAL_SUBTITLE_STATE, {
      type: "entity",
      id: "ent-1",
      name: "X",
      name_ja: "X",
      kind: "person",
      summary_ja: null,
      thumbnail_url: null,
      source: null,
      first_mentioned_at: 0,
    });
    expect(s).toEqual(INITIAL_SUBTITLE_STATE);
  });
});

describe("applyServerEvent: 最大行数", () => {
  it("maxLinesを超えたら古い行から破棄される", () => {
    let s: SubtitleState = INITIAL_SUBTITLE_STATE;
    for (let i = 1; i <= 5; i++) {
      s = applyServerEvent(s, interim(`seg-${i}`, `line ${i}`), 3);
    }
    expect(s.lines).toHaveLength(3);
    expect(s.lines.map((l) => (l.kind === "transcript" ? l.id : ""))).toEqual([
      "seg-3",
      "seg-4",
      "seg-5",
    ]);
  });

  it("破棄後もfinal差し替えは残存行に対して機能する", () => {
    let s: SubtitleState = INITIAL_SUBTITLE_STATE;
    for (let i = 1; i <= 4; i++) {
      s = applyServerEvent(s, interim(`seg-${i}`, `line ${i}`), 3);
    }
    s = applyServerEvent(s, final("seg-4", "line 4 done.", "[JA]4"), 3);
    expect(s.lines).toHaveLength(3);
    expect(s.lines[2]).toMatchObject({ id: "seg-4", state: "final" });
  });
});

describe("startNewSession(停止→再開。ui-design.md §6)", () => {
  it("字幕が無い場合は区切り行を挿入しない(初回開始)", () => {
    const s = startNewSession(INITIAL_SUBTITLE_STATE);
    expect(s.lines).toHaveLength(0);
  });

  it("セッション番号が進む", () => {
    const s = startNewSession(INITIAL_SUBTITLE_STATE);
    expect(s.session).toBe(INITIAL_SUBTITLE_STATE.session + 1);
  });

  it("字幕が残っている場合は末尾に「一時停止」区切り行を挿入する", () => {
    let s = applyServerEvent(INITIAL_SUBTITLE_STATE, interim("seg-1", "Hello"));
    s = startNewSession(s);
    expect(s.lines).toHaveLength(2);
    expect(s.lines[1]).toMatchObject({ kind: "divider" });
  });

  it("fatalを解除する(errorからの再試行)", () => {
    const s = applyServerEvent(INITIAL_SUBTITLE_STATE, error("busy", false));
    expect(s.fatal).toBe(true);
    expect(startNewSession(s).fatal).toBe(false);
  });

  it("再開後の同名セグメントIDは前セッションの行を差し替えず追加される", () => {
    let s = applyServerEvent(INITIAL_SUBTITLE_STATE, interim("seg-1", "before"));
    s = startNewSession(s);
    s = applyServerEvent(s, interim("seg-1", "after"));
    // [before, divider, after] — 前セッションのseg-1は上書きされない
    expect(s.lines).toHaveLength(3);
    expect(s.lines[0]).toMatchObject({ kind: "transcript", en: "before" });
    expect(s.lines[1]).toMatchObject({ kind: "divider" });
    expect(s.lines[2]).toMatchObject({ kind: "transcript", en: "after" });
  });

  it("再開後のfinalは再開後のinterimのみを差し替える", () => {
    let s = applyServerEvent(INITIAL_SUBTITLE_STATE, interim("seg-1", "before"));
    s = startNewSession(s);
    s = applyServerEvent(s, interim("seg-1", "after"));
    s = applyServerEvent(s, final("seg-1", "after.", "[JA]after."));
    expect(s.lines).toHaveLength(3);
    expect(s.lines[0]).toMatchObject({ en: "before", state: "interim" });
    expect(s.lines[2]).toMatchObject({ en: "after.", state: "final", ja: "[JA]after." });
  });
});

describe("タイムスタンプの累計換算(ui-design.md §4 B-4 / §6)", () => {
  it("初期状態のtimeOffsetは0", () => {
    expect(INITIAL_SUBTITLE_STATE.timeOffset).toBe(0);
  });

  it("startNewSessionで累計秒がオフセットとして設定される", () => {
    const s = startNewSession(INITIAL_SUBTITLE_STATE, 32);
    expect(s.timeOffset).toBe(32);
  });

  it("引数省略時(初回開始)はオフセット0", () => {
    const s = startNewSession(INITIAL_SUBTITLE_STATE);
    expect(s.timeOffset).toBe(0);
  });

  it("transcript行のstartにオフセットが加算される", () => {
    let s = startNewSession(INITIAL_SUBTITLE_STATE, 32);
    s = applyServerEvent(s, interim("seg-1", "after", 5));
    expect(s.lines[0]).toMatchObject({ kind: "transcript", start: 37 });
  });

  it("final差し替え後もオフセットが適用される", () => {
    let s = startNewSession(INITIAL_SUBTITLE_STATE, 32);
    s = applyServerEvent(s, interim("seg-1", "x", 5));
    s = applyServerEvent(s, final("seg-1", "x.", "[JA]x.", 5));
    expect(s.lines[0]).toMatchObject({ start: 37, state: "final" });
  });

  it("オフセット0のセッションではタイムスタンプはそのまま", () => {
    let s = startNewSession(INITIAL_SUBTITLE_STATE);
    s = applyServerEvent(s, interim("seg-1", "x", 5));
    expect(s.lines[0]).toMatchObject({ start: 5 });
  });
});

describe("formatTime", () => {
  it("0秒 → 00:00", () => {
    expect(formatTime(0)).toBe("00:00");
  });

  it("65.4秒 → 01:05(小数切り捨て)", () => {
    expect(formatTime(65.4)).toBe("01:05");
  });

  it("605秒 → 10:05", () => {
    expect(formatTime(605)).toBe("10:05");
  });

  it("3599秒 → 59:59", () => {
    expect(formatTime(3599)).toBe("59:59");
  });
});
