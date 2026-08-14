/** 受信JSONの検証・変換(parseServerEvent)。 */
import { describe, expect, it } from "vitest";

import { parseServerEvent } from "../lib/events";

describe("parseServerEvent", () => {
  it("transcriptイベント(interim)をパースできる", () => {
    const ev = parseServerEvent(
      JSON.stringify({
        type: "transcript",
        id: "seg-1",
        state: "interim",
        en: "Hello",
        ja: null,
        start: 0.0,
        end: 1.2,
      }),
    );
    expect(ev).toEqual({
      type: "transcript",
      id: "seg-1",
      state: "interim",
      en: "Hello",
      ja: null,
      start: 0.0,
      end: 1.2,
    });
  });

  it("transcriptイベント(final、ja付き)をパースできる", () => {
    const ev = parseServerEvent(
      JSON.stringify({
        type: "transcript",
        id: "seg-2",
        state: "final",
        en: "Hello.",
        ja: "[JA]Hello.",
        start: 0.0,
        end: 1.2,
      }),
    );
    expect(ev?.type).toBe("transcript");
    if (ev?.type === "transcript") {
      expect(ev.ja).toBe("[JA]Hello.");
    }
  });

  it("errorイベントをパースできる", () => {
    const ev = parseServerEvent(
      JSON.stringify({
        type: "error",
        code: "busy",
        message: "another session is active",
        recoverable: false,
      }),
    );
    expect(ev).toEqual({
      type: "error",
      code: "busy",
      message: "another session is active",
      recoverable: false,
    });
  });

  it("entityイベントをパースできる(スライス④スキーマ)", () => {
    const ev = parseServerEvent(
      JSON.stringify({
        type: "entity",
        id: "ent-1",
        name: "Jerome Powell",
        kind: "person",
        summary_ja: "FRB議長。",
        sources: [{ title: "Wikipedia", url: "https://example.com" }],
        first_mentioned_at: 130.2,
      }),
    );
    expect(ev?.type).toBe("entity");
  });

  it("不正なJSONは null", () => {
    expect(parseServerEvent("not-json")).toBeNull();
  });

  it("不明なtypeは null", () => {
    expect(parseServerEvent(JSON.stringify({ type: "pause" }))).toBeNull();
  });

  it("必須フィールド欠落のtranscriptは null", () => {
    expect(
      parseServerEvent(JSON.stringify({ type: "transcript", id: "seg-1" })),
    ).toBeNull();
  });

  it("不正なerror codeは null", () => {
    expect(
      parseServerEvent(
        JSON.stringify({ type: "error", code: "oom", message: "m", recoverable: true }),
      ),
    ).toBeNull();
  });

  it("JSONだがオブジェクトでない場合は null", () => {
    expect(parseServerEvent("42")).toBeNull();
    expect(parseServerEvent('"transcript"')).toBeNull();
  });
});
