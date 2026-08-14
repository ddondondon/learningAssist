/**
 * サーバーイベントの受信JSONの検証・変換(スタブ — 手順5で実装)。
 */
import type { ServerEvent } from "./types";

/**
 * 受信テキストフレームを ServerEvent として検証する。
 * JSONとして不正、type不明、必須フィールド欠落の場合は null を返す
 * (不正イベントは無視し、UIを壊さない方針)。
 */
export function parseServerEvent(raw: string): ServerEvent | null {
  void raw;
  throw new Error("not implemented");
}
