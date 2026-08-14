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

## セットアップ・実行

(手順3以降で追記)
