/** エンティティカード欄のプレースホルダ(ui-design.md §4-C。スライス④で実装)。 */
import styles from "./EntityPanel.module.css";

export default function EntityPanel() {
  return (
    <section className={styles.panel}>
      <h2 className={styles.title}>関連情報</h2>
      <div className={styles.placeholder}>
        ライブ中に登場した人物・トピックの情報がここに表示されます(準備中)
      </div>
    </section>
  );
}
