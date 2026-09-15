/** エンティティカード欄の状態ロジック(ui-design.md §4-C)。 */
import { describe, expect, it } from "vitest";

import {
  INITIAL_ENTITY_STATE,
  applyEntityEvent,
  startNewEntitySession,
  type EntityPanelState,
} from "../lib/entities";
import type { EntityEvent, ErrorEvent } from "../lib/types";

function entity(id: string, name = "Jerome Powell"): EntityEvent {
  return {
    type: "entity",
    id,
    name,
    name_ja: "ジェローム・パウエル",
    kind: "person",
    summary_ja: "FRB議長。",
    thumbnail_url: null,
    source: { title: "Wikipedia", url: "https://ja.wikipedia.org/wiki/x" },
    first_mentioned_at: 10.0,
  };
}

function entityFailed(): ErrorEvent {
  return {
    type: "error",
    code: "entity_failed",
    message: "extraction failed",
    recoverable: true,
  };
}

describe("applyEntityEvent: カード追加", () => {
  it("entityイベントでカードが追加される", () => {
    const s = applyEntityEvent(INITIAL_ENTITY_STATE, entity("ent-1"));
    expect(s.cards).toHaveLength(1);
    expect(s.cards[0]).toMatchObject({ id: "ent-1", name_ja: "ジェローム・パウエル" });
  });

  it("新着順(先頭が最新)で並ぶ", () => {
    let s = applyEntityEvent(INITIAL_ENTITY_STATE, entity("ent-1", "A"));
    s = applyEntityEvent(s, entity("ent-2", "B"));
    expect(s.cards.map((c) => c.id)).toEqual(["ent-2", "ent-1"]);
  });

  it("上限を超えたら古いカード(末尾)から破棄される", () => {
    let s: EntityPanelState = INITIAL_ENTITY_STATE;
    for (let i = 1; i <= 5; i++) {
      s = applyEntityEvent(s, entity(`ent-${i}`), 3);
    }
    expect(s.cards.map((c) => c.id)).toEqual(["ent-5", "ent-4", "ent-3"]);
  });

  it("重複IDのentityイベントは無視される", () => {
    let s = applyEntityEvent(INITIAL_ENTITY_STATE, entity("ent-1"));
    s = applyEntityEvent(s, entity("ent-1"));
    expect(s.cards).toHaveLength(1);
  });

  it("元の状態を変更しない(イミュータブル)", () => {
    const before = applyEntityEvent(INITIAL_ENTITY_STATE, entity("ent-1"));
    const cardsBefore = before.cards.slice();
    applyEntityEvent(before, entity("ent-2"));
    expect(before.cards).toEqual(cardsBefore);
  });
});

describe("applyEntityEvent: エラー・他イベント", () => {
  it("entity_failedで注意行フラグが立つ(カードは変わらない)", () => {
    const s = applyEntityEvent(INITIAL_ENTITY_STATE, entityFailed());
    expect(s.errorNotice).toBe(true);
    expect(s.cards).toHaveLength(0);
  });

  it("entity_failed以外のerrorは無視される(字幕側で扱う)", () => {
    const s = applyEntityEvent(INITIAL_ENTITY_STATE, {
      type: "error",
      code: "asr_failed",
      message: "x",
      recoverable: true,
    });
    expect(s).toEqual(INITIAL_ENTITY_STATE);
  });

  it("transcriptイベントは無視される", () => {
    const s = applyEntityEvent(INITIAL_ENTITY_STATE, {
      type: "transcript",
      id: "seg-1",
      state: "interim",
      en: "Hello",
      ja: null,
      start: 0,
      end: 1,
    });
    expect(s).toEqual(INITIAL_ENTITY_STATE);
  });
});

describe("startNewEntitySession", () => {
  it("再開時にカードと注意行をクリアする(セッション内スコープ)", () => {
    let s = applyEntityEvent(INITIAL_ENTITY_STATE, entity("ent-1"));
    s = applyEntityEvent(s, entityFailed());
    const cleared = startNewEntitySession(s);
    expect(cleared.cards).toHaveLength(0);
    expect(cleared.errorNotice).toBe(false);
  });
});
