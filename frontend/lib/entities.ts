/**
 * エンティティカード欄の状態ロジック(スタブ — GREENフェーズで実装)。
 *
 * ui-design.md §4-C:
 * - カードは新着順(先頭が最新)。上限20枚、超過時は古い順(末尾)から破棄
 * - entity_failed 受信時は欄上部の控えめな注意行を表示(字幕には出さない)
 * - カードはセッション内スコープ(再開時にクリア)
 */
import type { ServerEvent } from "./types";

export interface EntityCard {
  id: string;
  name: string;
  name_ja: string;
  kind: "person" | "org" | "topic";
  summary_ja: string | null;
  thumbnail_url: string | null;
  source: { title: string; url: string } | null;
  first_mentioned_at: number;
}

export interface EntityPanelState {
  cards: EntityCard[];
  /** entity_failed 受信で true(C-7の注意行表示用) */
  errorNotice: boolean;
}

export const MAX_CARDS_DEFAULT = 20;

export const INITIAL_ENTITY_STATE: EntityPanelState = {
  cards: [],
  errorNotice: false,
};

/**
 * サーバーイベントを適用した新しい状態を返す(元の状態は変更しない)。
 * entity / error(entity_failed) 以外のイベントは無視する。
 */
export function applyEntityEvent(
  state: EntityPanelState,
  event: ServerEvent,
  maxCards: number = MAX_CARDS_DEFAULT,
): EntityPanelState {
  if (event.type === "entity") {
    if (state.cards.some((card) => card.id === event.id)) {
      return state; // 重複IDは無視(排除はバックエンド責務。防御的に)
    }
    const card: EntityCard = {
      id: event.id,
      name: event.name,
      name_ja: event.name_ja,
      kind: event.kind,
      summary_ja: event.summary_ja,
      thumbnail_url: event.thumbnail_url,
      source: event.source,
      first_mentioned_at: event.first_mentioned_at,
    };
    const cards = [card, ...state.cards].slice(0, maxCards); // 新着順・古い末尾から破棄
    return { ...state, cards };
  }
  if (event.type === "error" && event.code === "entity_failed") {
    return { ...state, errorNotice: true };
  }
  return state; // transcriptや他のerrorは字幕側で扱う
}

/** キャプチャ(再)開始時: カードと注意行をクリアする(セッション内スコープ)。 */
export function startNewEntitySession(
  state: EntityPanelState,
): EntityPanelState {
  void state;
  return { cards: [], errorNotice: false };
}
