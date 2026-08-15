# スライス② 内部設計書(ソースから逆生成)

生成日: 2026-08-15(コミット `5204a5a` 時点の実装より)。
本書は実装の内部構造理解のための逆生成ドキュメント。仕様の正は `docs/` 直下の各文書(画面仕様は `ui-design.md`)。

## 1. コンポーネント構成

```
frontend/
├── app/
│   ├── layout.tsx               # ルートレイアウト(メタデータ・globals.css)
│   ├── page.tsx                 # SC-01メイン画面("use client"。1画面構成)
│   ├── useCaptureSession.ts     # キャプチャセッションの状態管理フック(中核)
│   └── components/
│       ├── Header.tsx           # A: アプリ名・接続状態・累計経過時間・開始/停止ボタン
│       ├── SubtitleStream.tsx   # B: 字幕ストリーム(自動スクロール・「最新へ」・区切り行)
│       └── EntityPanel.tsx      # C: エンティティ欄プレースホルダ(スライス④で実装)
├── lib/                         # 純粋関数(Vitestユニットテスト対象)
│   ├── types.ts                 # WSメッセージ型(messages.pyと1:1対応・手書き同期)
│   ├── audio.ts                 # downsampleTo16k / float32ToPcm16
│   ├── events.ts                # parseServerEvent(受信JSON検証)
│   ├── subtitles.ts             # 字幕状態リデューサ(applyServerEvent / startNewSession)
│   └── elapsed.ts               # totalElapsedSeconds(累計経過時間)
└── public/worklet/
    └── pcm-processor.js         # AudioWorkletプロセッサ(静的配信・ビルド対象外)
```

## 2. データフロー(キャプチャ中)

```
YouTubeタブ音声
  → getDisplayMedia(video即破棄・audio: echoCancellation等OFF)
  → AudioContext + AudioWorkletNode("pcm-processor")
      … Workletはモノラル集約と4096サンプルのバッファリングのみ
  → port.postMessage(Float32Array)
  → [主スレッド] downsampleTo16k(実サンプルレート→16kHz) → float32ToPcm16
  → pcmQueueに蓄積 → 250msごとにflushAudio() → WebSocketバイナリ送信
  ← WebSocketテキスト受信 → parseServerEvent(不正イベントは無視)
  → applyServerEvent(字幕状態リデューサ) → React再描画
```

送信順序は start(JSON)→ バイナリ → stop(JSON)(interfaces.md §1.2)。

## 3. 状態管理の仕組み

### 3.1 画面状態(useCaptureSession)

| 状態 | 型 | 内容 |
|---|---|---|
| status | CaptureStatus | idle / connecting / capturing / error(ui-design.md §5の遷移表どおり) |
| subtitles | SubtitleState | 字幕行リスト・fatal・セッション番号・タイムスタンプオフセット |
| elapsedSeconds | number | 累計経過時間(1秒ごとに更新) |
| notice | string \| null | 共有キャンセル・切断等の通知メッセージ |

リソース(WebSocket / MediaStream / AudioContext / タイマー / 送信キュー)はrefで保持し、
`releaseResources()` が停止・切断・エラー・アンマウントの全経路で確実に解放する。

### 3.2 字幕状態(lib/subtitles.ts — 純粋リデューサ)

- `SubtitleState.lines`: TranscriptLine / ErrorLine / DividerLine の配列(最大200行、古い行から破棄)
- **interim→final差し替え**: 同一セッション かつ 同一セグメントIDの行を同位置で置換
- **セッション管理**: `startNewSession(state, 累計秒)` が開始のたびにセッション番号を進める。
  バックエンドはセッションごとに `seg-1` から再採番するため、差し替え照合は
  `(session, id)` の組で行い、セッションをまたぐ誤上書きを防ぐ
- **区切り行**: 再開時に既存字幕があれば「一時停止」区切り(DividerLine)を挿入
- **タイムスタンプ累計換算**: `timeOffset`(前セッションまでの累計秒)を
  transcriptの `start` に加算し、ヘッダーの累計経過時間と同一起点で表示

### 3.3 累計経過時間

- `accumulatedSecondsRef`(過去セッション累計)+ `sessionStartedAtRef`(現セッション開始時刻)
- 表示値は `totalElapsedSeconds(累計, 開始時刻, 現在時刻)`(純粋関数)
- 停止・fatal・予期しない切断のタイミングで `settleElapsed()` が現セッション分を累計へ繰り入れる

## 4. エラー・停止経路の整理

| 経路 | トリガー | 処理 |
|---|---|---|
| 正常停止 | 停止ボタン / トラックended(ブラウザの共有停止) | stop送信 → 全解放 → idle(字幕は残す) |
| 致命的エラー | error(recoverable=false)受信(busy等) | 全解放 → error(ヘッダー赤。再開ボタンで再試行) |
| 予期しない切断 | ws.onclose(正常停止時はハンドラを外している) | 全解放 → notice表示 → idle |
| 共有キャンセル | getDisplayMedia例外 | notice表示 → idle |
| 音声トラックなし | 「タブの音声も共有する」未チェック | トラック解放 → notice表示 → idle |

自動再接続は実装しない(スコープ外。開始ボタンから手動再試行)。

## 5. テスト構成との対応

| テストファイル | 対象 |
|---|---|
| tests/audio.test.ts | ダウンサンプリング(48k/44.1k/16k、線形補間)、PCM16変換(クリッピング・境界値) |
| tests/events.test.ts | 受信JSON検証の正常系・異常系 |
| tests/subtitles.test.ts | interim/final差し替え、エラー行、fatal、最大行数、セッション区切り、ID衝突非差し替え、タイムスタンプ累計換算、formatTime |
| tests/elapsed.test.ts | 累計経過時間の計算 |

ブラウザAPI依存部(getDisplayMedia / AudioWorklet / WebSocket接続)は手動結合テストで確認
(test-plan.md §4。2026-08-15 全項目OK確認済み)。
