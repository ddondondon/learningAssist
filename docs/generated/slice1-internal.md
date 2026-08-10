# スライス① 内部設計書(ソースから逆生成)

生成日: 2026-08-10(コミット `8599712` 時点の実装より)。
本書は実装の内部構造理解のための逆生成ドキュメント。仕様の正は `docs/` 直下の各文書。

## 1. モジュール構成

```
backend/app/
├── main.py                  # FastAPIエントリポイント・create_appファクトリ(DI)
├── ws/
│   └── messages.py          # WebSocketメッセージのPydanticスキーマ
├── pipeline/
│   ├── ring_buffer.py       # RingBuffer(受信バッファ)
│   ├── segmenter.py         # SegmenterConfig / SpeechDetector / VADSegmenter
│   ├── silero.py            # SileroSpeechDetector(本番VAD、遅延import)
│   ├── finalize.py          # SentenceFinalizer(文確定判定)
│   └── pipeline.py          # TranscriptionPipeline(全体制御)
├── asr/
│   ├── base.py              # AudioSegment / ASRResult / ASREngine(抽象IF)
│   ├── fake.py              # FakeASR(テスト用)
│   └── mlx_whisper_asr.py   # MlxWhisperASR(本番、遅延import)
└── translate/
    ├── base.py              # Translator(抽象IF)
    └── fake.py              # FakeTranslator(①の翻訳実装を兼ねる)
backend/scripts/
└── send_wav.py              # WAV送信クライアント(実時間250msチャンク)
```

## 2. データフロー

```
音声チャンク(bytes)
  → TranscriptionPipeline.process_chunk
      → RingBuffer(受信バッファ、上限60秒分)
      → VADSegmenter.push          … 512サンプル(32ms)フレームごとにVAD判定
          → AudioSegment(発話区間) … 無音500ms / 最大9.0sで切り出し、発話300ms未満は破棄
      → ASREngine.transcribe        … 抽象IF経由(実体はmlx-whisper or Fake)
      → TranscriptEvent(interim)発火
      → SentenceFinalizer           … 文末記号 / 次セグメント到着 / 無音2秒
      → Translator.translate        … 抽象IF経由(①ではFakeTranslator)
      → TranscriptEvent(final)発火
```

## 3. 主要クラスの責務一覧

| クラス | 場所 | 責務 | 主要メソッド |
|---|---|---|---|
| RingBuffer | pipeline/ring_buffer.py | バイト列の先入れ先出しバッファ。容量超過時は最古から破棄 | append / pop / clear |
| VADSegmenter | pipeline/segmenter.py | PCM16ストリームをフレーム化し、注入されたSpeechDetectorの発話確率で発話セグメントを切り出す。時刻はサンプル数基準で計算 | push / flush / silence_duration |
| SegmenterConfig | pipeline/segmenter.py | VADパラメータの設定値(閾値0.5・無音500ms・最大9.0s・最小300ms) | (dataclass) |
| SileroSpeechDetector | pipeline/silero.py | Silero VADで1フレームの発話確率を返す。torch類はコンストラクタ内で遅延import | \_\_call\_\_ |
| SentenceFinalizer | pipeline/finalize.py | 文確定判定の初期ルール3種を状態機械として実装。保留は高々1セグメント | add / on_silence |
| TranscriptionPipeline | pipeline/pipeline.py | 全体制御。状態遷移表(interfaces.md §3)どおりのイベント発火、ASR処理速度(実時間比)のログ出力 | process_chunk / finish |
| FakeASR | asr/fake.py | シナリオ(文字列/例外)を順に返すテスト用ASR | transcribe |
| MlxWhisperASR | asr/mlx_whisper_asr.py | mlx-whisperラッパー。asyncio.Lockで直列化(キュー投入型)、推論はto_threadでイベントループ外 | transcribe |
| FakeTranslator | translate/fake.py | `"[JA]"+text` を返す。chars_usedで累計文字数を計上。fail=Trueで失敗系を再現 | translate / chars_used |
| create_app | main.py | FastAPI生成とDI。/ws/audio のstart/stop制御・busy拒否(同時接続1) | - |

## 4. DI(依存注入)の仕組み

`create_app(*, asr, translator, detector, segmenter_config)` のキーワード引数に抽象IF実装を注入する(承認済み方式)。

- テスト: `create_app(asr=FakeASR(...), translator=FakeTranslator(), detector=fake_detector)`
- 本番: 引数省略時、**startメッセージ受信時**に `_default_asr()` / `_default_detector()` が
  `MlxWhisperASR` / `SileroSpeechDetector` を関数内importで解決する
- これによりモジュールimport時に `mlx_whisper` / `torch` が評価されず、CI(Linux)で
  ユニットテストが通る。`tests/test_no_heavy_imports.py` が構造を担保
- ①の翻訳デフォルトはFakeTranslator(DeepLTranslatorはスライス③で追加・切替)

## 5. WebSocketセッションのライフサイクル(main.py)

1. accept後、`app.state.busy` が真なら `error(busy, recoverable=false)` を送って即close(同時接続1)
2. `start` 受信でパイプライン生成(このタイミングで本番実装を遅延解決)
3. バイナリフレーム → `pipeline.process_chunk`(イベントは同一WebSocketへJSONでpush)
4. `stop` 受信 → `pipeline.finish()`(flush+未確定分の強制final化)。接続は維持され再startできる
5. 切断(disconnect)で `busy` を解放

## 6. セグメントID・状態の持ち方

- セグメントIDは `seg-<連番>`(接続内のパイプライン生成ごとに1から)
- `TranscriptionPipeline._interim_by_id` がfinal待ちinterimを保持し、確定時にpop
  (SentenceFinalizerの確定済み判定と合わせ、二重final化を防ぐ)
- 確定順序: 保留セグメント → 当該セグメント(次セグメント到着と文末記号が同時成立時)

## 7. テスト構成との対応

| テストファイル | 対象 |
|---|---|
| test_ring_buffer.py | RingBufferの境界条件 |
| test_segmenter.py | 無音分割・最大長強制分割・短セグメント破棄・任意チャンク長・無音時間追跡 |
| test_finalize.py | 文確定3ルールと二重確定防止 |
| test_fakes.py | FakeASR / FakeTranslator自体の仕様 |
| test_messages.py | スキーマの正常系・異常系 |
| test_pipeline.py | Fakeによる interim→final シーケンスと失敗系の状態遷移 |
| test_ws_audio.py | WS一連フロー・busy拒否・再接続 |
| test_no_heavy_imports.py | 重量級依存の遅延import構造の担保 |
| test_integration_wav.py | 実VAD+実ASRでの緩い統合検証(-m integration、CI除外) |
