/**
 * エンティティカード欄(ui-design.md §4-C)。
 * - C-1: タイトル+セッション内カード枚数
 * - C-2: 新着順カードリスト(縦スクロール)
 * - C-3〜C-6: 名前(日本語+原語)・種別バッジ・要約省略表示・サムネイル・リンク
 * - C-7: entity_failed の控えめな注意行(字幕には出さない)
 * - C-8: 空状態はプレースホルダ
 */
import type { EntityPanelState } from "@/lib/entities";
import styles from "./EntityPanel.module.css";

const KIND_LABEL: Record<string, string> = {
  person: "人物",
  org: "組織",
  topic: "トピック",
};

interface Props {
  state: EntityPanelState;
}

export default function EntityPanel({ state }: Props) {
  const { cards, errorNotice } = state;
  return (
    <section className={styles.panel}>
      <div className={styles.header}>
        <h2 className={styles.title}>関連情報</h2>
        {cards.length > 0 && (
          <span className={styles.count}>{cards.length}件</span>
        )}
      </div>
      {errorNotice && (
        <p className={styles.notice}>
          関連情報の取得に一部失敗しました(字幕には影響ありません)
        </p>
      )}
      {cards.length === 0 ? (
        <div className={styles.placeholder}>
          ライブ中に登場した人物・トピックの情報がここに表示されます
        </div>
      ) : (
        <ul className={styles.cardList}>
          {cards.map((card) => (
            <li key={card.id} className={styles.card}>
              {card.thumbnail_url !== null ? (
                // eslint-disable-next-line @next/next/no-img-element -- 外部(Wikipedia)画像のためnext/imageは使わない
                <img
                  className={styles.thumbnail}
                  src={card.thumbnail_url}
                  alt=""
                />
              ) : (
                <span className={styles.thumbnailFallback} aria-hidden>
                  {card.kind === "person" ? "👤" : card.kind === "org" ? "🏢" : "📌"}
                </span>
              )}
              <div className={styles.cardBody}>
                <div className={styles.cardHeader}>
                  <span className={styles.nameJa}>{card.name_ja}</span>
                  {card.name !== card.name_ja && (
                    <span className={styles.nameEn}>{card.name}</span>
                  )}
                  <span className={`${styles.badge} ${styles[card.kind]}`}>
                    {KIND_LABEL[card.kind]}
                  </span>
                </div>
                {card.summary_ja !== null ? (
                  <p className={styles.summary}>{card.summary_ja}</p>
                ) : (
                  <p className={styles.noInfo}>
                    Wikipediaに情報が見つかりませんでした
                  </p>
                )}
                {card.source !== null && (
                  <a
                    className={styles.sourceLink}
                    href={card.source.url}
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    {card.source.title} で見る ↗
                  </a>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
