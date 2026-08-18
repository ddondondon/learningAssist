# アーキテクチャ設計書 — learningAssist

## 1. 全体構成

```
┌─ ブラウザ(Chrome系) ──────────────────────────────┐
│  タブ1: YouTubeライブ      タブ2: 本アプリ(Next.js)   │
│                            ├ getDisplayMediaで        │
│                            │  タブ1の音声をキャプチャ  │
│                            ├ AudioWorklet+lib変換:     │
│                            │  Float32 → 16kHz PCM16   │
│                            └ 字幕/カード表示           │
└───────────────┬──────────────────────────┘
                │ WebSocket
                │  上り: 音声チャンク(バイナリ)
                │  下り: transcript / entity イベント(JSON)
┌───────────────▼──────────────────────────┐
│  FastAPI バックエンド                                │
│  /ws/audio                                          │
│    → リングバッファ → VAD(Silero) → セグメント化     │
│    → ASREngine(抽象IF) ──実装: MlxWhisperASR / Fake │
│    → 文確定判定 → Translator(抽象IF)                │
│                    ──実装: DeepLTranslator / Fake   │
│    → transcript イベント push                        │
│  エンティティワーカー(非同期タスク)                    │
│    → finalテキストをバッファ → LLMで固有名詞抽出      │
│    → 既出集合で重複排除 → Web検索API → entity push   │
└─────────────────────────────────────────┘
```

## 2. 主要な設計判断と理由

### 2.1 音声取得: ブラウザ側タブキャプチャ(案A)
- `getDisplayMedia` でユーザー自身がYouTubeタブの音声を共有する方式
- 理由: サーバーがYouTubeへアクセスしない(規約・仕様変更リスクの回避)。サーバーは「PCMを受けて字幕を返す自己完結したWebSocketサービス」になり、将来のAWS移行が容易
- 制約: Chrome系限定。タブ共有時のミュート挙動は初回に動作確認する
- 不採用案(案B): yt-dlpによるサーバーサイドHLS取得。規約グレー・保守コスト高のため見送り

### 2.2 ASR: mlx-whisper(`small`)
- M1 MacではCTranslate2(faster-whisper)がMetal GPU非対応のため、Apple MLXベースのmlx-whisperを採用
- Pythonから直接呼べるためFastAPI統合が容易。代替候補はwhisper.cpp(サーバーモード/pywhispercpp)
- モデルは `small` 開始。熱スロットリングで遅延悪化時は `base` へフォールバック可能にする(設定値化)
- Whisperはバッチ処理向けのため、VAD区切りによる擬似ストリーミングとする

### 2.3 翻訳: DeepL API(無料枠)
- usage APIの `character_limit` を分母とする残量管理(現行プラン: API Developer、総量100万文字・月次リセットなし)。文字数カウンタを実装し、使用量と残量を可視化する
- final確定した文単位で翻訳する(断片翻訳は品質が崩れるため)

### 2.4 抽象化方針(移行性の担保)
- `ASREngine` / `Translator` を抽象IFとして定義し、パイプラインは具象実装を知らない
- ASREngineは「キューに投げて結果を待つ」形のIFとし、将来のワーカー多重化(複数ユーザー対応)に備える
- 将来の差し替え候補:
  - ASR: faster-whisper + CUDA(AWS EC2 g4dn系)、ストリーミングASR API(Deepgram等)
  - 翻訳: Claude Haiku等のLLM(文脈考慮が必要になった場合)

### 2.5 デプロイ(将来)
- バックエンド: EC2 + Docker(WebSocket常時接続 + 常駐推論のため。Lambda/App Runnerは不適)
- フロント: Amplify Hosting / S3+CloudFront / Vercel いずれか
- HTTPS/WSS: ALB + ACM。APIキーはSecrets Manager
- GPUインスタンスは視聴時のみ起動する運用でコスト抑制

## 3. プロセスフロー(スライス①〜③時点)

1. フロント(またはテストスクリプト)が `/ws/audio` に接続し、16kHz PCM16チャンクを送信
2. バックエンドはチャンクをリングバッファへ追記
3. VADが無音を検出、または最大セグメント長(8〜10s)到達で発話セグメントを切り出す
4. セグメントをASREngineのキューへ投入 → 英語テキスト取得
5. セグメントを `interim` として即push(スライス③以降のUI用)
6. 文確定判定で `final` 化 → Translatorで日本語化 → `final` イベントをpush
7. フロントはセグメントIDで表示を差し替える

## 4. 状態を持つ箇所

| 状態 | 保持場所 | 備考 |
|---|---|---|
| 音声リングバッファ | バックエンド(メモリ) | 接続ごとに1つ |
| セグメント状態(interim/final/translated) | バックエンド(メモリ) | 状態遷移表はinterfaces.md参照 |
| 既出エンティティ集合 | バックエンド(メモリ) | セッションスコープ。永続化は将来検討 |
| DeepL使用文字数 | バックエンド(メモリ+ログ出力) | 無料枠監視用 |

## 5. 非機能面の設計上の配慮

- **熱対策(M1 Air)**: VAD区切りにより無音区間は推論しない。モデルサイズを設定で切替可能に。統合テストで長時間処理時の速度推移を計測する
- **字幕をブロックしない**: エンティティ抽出・検索は独立した非同期タスクとし、ASR/翻訳パイプラインと分離する
- **CI互換性**: mlx-whisperはmacOS専用のため、CI(GitHub Actions / Linux)ではFake実装でテストする
