/** 累計経過時間の計算(ui-design.md §4 A-3: 停止をまたいで累積)。 */
import { describe, expect, it } from "vitest";

import { totalElapsedSeconds } from "../lib/elapsed";

describe("totalElapsedSeconds", () => {
  it("セッション外(null)は累計値をそのまま返す", () => {
    expect(totalElapsedSeconds(30, null, 999_999)).toBe(30);
  });

  it("セッション中は累計 + 現在セッションの経過秒", () => {
    expect(totalElapsedSeconds(30, 10_000, 15_400)).toBe(35); // 30 + floor(5.4)
  });

  it("セッション開始直後は累計値のみ", () => {
    expect(totalElapsedSeconds(0, 10_000, 10_000)).toBe(0);
  });

  it("累計0・経過61秒 → 61", () => {
    expect(totalElapsedSeconds(0, 0, 61_000)).toBe(61);
  });
});
