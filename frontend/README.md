# learningAssist frontend

タブ音声キャプチャ → WebSocket送信 → 字幕表示(interim/final差し替え)を行うNext.jsフロントエンド。
画面仕様は `../docs/ui-design.md`、メッセージ仕様は `../docs/interfaces.md` を正とする。

## タブ共有時のミュート挙動(実機確認結果: 2026-08-14)

スパイク(getDisplayMediaによるタブ音声キャプチャ)での確認結果:

- **タブ共有ダイアログ**: 「Chromeタブ」→ 対象タブ選択 +「タブの音声も共有する」チェックで音声共有可能
- **audioトラック**: 1本取得できる。settingsは `channelCount: 1`(タブ音声は最初からモノラル)、`sampleRate: 48000`
- **ミュート挙動**: **共有中もYouTubeタブ側の音はミュートされず聞こえ続ける**(回避策は不要)
- **AudioContext.sampleRate**: 48000Hz(実測。ただし実装は実サンプルレート起点で変換し、48kHz固定と決め打ちしない)
- 補足: `echoCancellation` / `noiseSuppression` / `autoGainControl` がデフォルトONだった。
  タブ音声のキャプチャには不要な処理のため、本実装では制約指定でOFFにする

## 技術スタックと選定理由

| 項目 | バージョン | 選定理由 |
|---|---|---|
| Node.js | v25.8.2(開発機) | 開発機導入済みのもの。Next.js 16の要求(>=20)を満たす |
| Next.js | 16.3.1 | CLAUDE.md指定(Next.js + TypeScript)。導入時の最新安定版。App Router使用 |
| React | 19.2.8 | Next.js 16の同梱想定バージョン |
| TypeScript | 6.0.3 | 導入時の最新安定版。strict有効 |
| Vitest | 4.1.10 | 純粋関数のユニットテスト用。設定が軽くESM前提で扱いやすい |
| ESLint | 9.39.5 + eslint-config-next | Next.js 16では `next lint` が廃止のため、flat config + `eslint` CLI直接実行 |

- CSSは**素のCSS Modules**を採用(追加依存ゼロ。1画面構成のためユーティリティフレームワークは過剰と判断)
- パッケージ管理はnpm(Node同梱。バックエンド同様、追加ツールを増やさない方針)

## セットアップ・実行

```bash
cd frontend
npm install

npm run dev    # 開発サーバー(http://localhost:3000)
npm test       # ユニットテスト(Vitest)
npm run lint   # ESLint
npm run build  # 本番ビルド
```

バックエンド(`ws://127.0.0.1:8000/ws/audio`)を別途起動しておくこと。
接続先を変える場合は `.env.example` を `.env.local` にコピーして `NEXT_PUBLIC_WS_URL` を設定する。
