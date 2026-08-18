# スライス③ 内部設計書(ソースから逆生成)

生成日: 2026-08-18(コミット `aeec3bf` 時点の実装より)。
本書は実装の内部構造理解のための逆生成ドキュメント。仕様の正は `docs/` 直下の各文書。

## 1. スライス③で追加・変更されたモジュール

```
backend/app/
├── main.py                 【変更】起動時設定検証(フェイルファスト)、lifespanウォームアップ、
│                                  quota通知、usageログ、AsyncioScheduler配線、logging設定
├── pipeline/
│   ├── pipeline.py         【変更】タイマー駆動の文確定、翻訳の非同期タスク化
│   ├── finalize.py         【変更】pending_id / silence_timeout_s プロパティ公開
│   └── scheduler.py        【新規】Scheduler抽象 + AsyncioScheduler実装
├── asr/
│   └── warmup.py           【新規】warmup_asr(無音1秒で1回transcribe)
└── translate/
    ├── deepl.py            【新規】DeepLTranslator / Usage / is_quota_exceeded / TranslationError
    └── select.py           【新規】resolve_translator(翻訳係の選択と設定検証)
```

## 2. DeepLTranslator(translate/deepl.py)

- `Translator` 抽象IF準拠。`httpx.AsyncClient` を内包し、認証は `DeepL-Auth-Key` ヘッダ
- `translate()`: POST `/translate`(form: text / source_lang / target_lang)。成功時のみ
  `chars_used` に加算。HTTP・ネットワーク・payload解釈の失敗はすべて `TranslationError` に
  変換(パイプラインの既存の翻訳失敗経路 `final(ja=null)` + `error(translate_failed)` に乗る)
- `get_usage()`: GET `/usage` → `Usage(character_count, character_limit)`
- `is_quota_exceeded(usage, ratio)`: `character_count >= character_limit × ratio`。
  上限値はハードコードしない(プラン変更に自動追従)
- テストは `httpx.MockTransport` をコンストラクタ注入(実通信なし・キー不要でCI実行)

## 3. 翻訳係の選択とフェイルファスト(translate/select.py + main.py)

```
create_app() 時点(=サーバー起動時):
  translator引数が注入されていれば → 検証スキップ(テスト構成)
  それ以外 → resolve_translator(TRANSLATOR, DEEPL_API_KEY) で検証
    - 未指定+キーあり → deepl
    - 未指定+キーなし → fake + 警告ログ(暗黙フォールバック)
    - "deepl"+キーなし → ValueError(起動失敗)
    - 不正値          → ValueError(起動失敗)
start受信時:
  選択結果に応じて実体化(遅延解決)。DeepLTranslatorはセッション単位で生成し、
  stop/切断時にaclose()。chars_usedはセッション増分として終了時にログ出力
```

## 4. ウォームアップ(asr/warmup.py + main.py lifespan)

- FastAPIの `lifespan` で起動時に `asyncio.create_task(startup_tasks())` を発行
  (バックグラウンド実行。起動やCI・Fake構成をブロックしない)
- `warmup_asr`: 無音1秒のAudioSegmentで `transcribe` を1回実行。所要時間をログ出力し、
  失敗しても例外を握りつぶして起動継続
- あわせてdeepl構成では起動時usageをログ出力(一時クライアントを生成し、取得後にaclose)
- TestClientは `with client:` を使わない限りlifespanを起動しないため、既存ユニットテストに
  影響しない。実行時実測: warmup 1.4秒、初回セグメント x7.0 realtime(50秒遅延解消)

## 5. タイマー駆動の文確定(pipeline/scheduler.py + pipeline.py)

```
process_chunk() の末尾:
  既存タイマーをキャンセル
  確定待ち(finalizer.pending_id)があれば
    delay = max(0, 2.0秒 - 現在の無音継続時間)
    scheduler.call_later(delay, fire) を予約
fire() 発火時(=無音2秒到達):
  finalizer.on_silence(2.0) → 確定対象を _finalize()
```

- チャンク到着時の従来の確定経路(on_silence評価)はそのまま残る。二重確定は
  `_interim_by_id.pop()` のNoneガードと `SentenceFinalizer` の保留解除で防止
- `Scheduler` はProtocol。本番は `AsyncioScheduler`(`loop.call_later` + `ensure_future`)、
  テストは擬似時計 `FakeScheduler`(`advance()` で針を進める。実時間sleepなし)
- 切断等でfinish()を経ない終了時は `pipeline.abort()` がタイマーを取り消す

## 6. 翻訳の非同期化(pipeline.py)

- `_finalize()` は翻訳を `asyncio.create_task(_translate_and_emit(...))` に委譲し、
  即座に制御を返す → 翻訳待ちの間も後続セグメントのASR・interim発火が進む
- 実行中タスクは `_translation_tasks` で追跡し、`finish()` で全完了を待つ
- **finalイベントの発火順序は保証しない**(interfaces.md §1.3)。フロントはID差し替えのため
  表示は壊れない。emit先が閉じている場合(切断後のタイマー発火等)は握りつぶしてログのみ

## 7. quota_warning と usageログ(main.py)

- セッションstart処理の最後に、翻訳係が `get_usage` を持つ場合のみ公式usageを取得し、
  `is_quota_exceeded(usage, QUOTA_WARNING_RATIO)` なら `error(quota_warning, recoverable=true)`
  を1回emit(=1セッション1回。再startで再判定・再通知)
- usage取得失敗は警告ログのみ(セッションは継続)
- ログ出力ポイント: 起動時(startup)/ セッション終了時(session end + 増分chars)

## 8. テスト構成との対応(③追加分)

| テストファイル | 対象 | 件数 |
|---|---|---|
| test_deepl.py | HTTPモックでリクエスト組み立て・応答解釈・エラー変換・chars_used・usage・quota判定 | 8 |
| test_translator_select.py | 選択ロジック6件 + create_app起動時フェイルファスト2件 | 8 |
| test_warmup.py | 起動時1回transcribe・失敗時も継続 | 2 |
| test_pipeline_slice3.py | 擬似時計での無音2秒確定・二重確定なし・遅い翻訳の非ブロック | 3 |
| test_ws_quota.py | 閾値超過で1回・閾値未満なし・再startで再通知・usage APIなし構成は発火なし | 4 |
| test_deepl_live.py | 実接続(翻訳1件+usage)。キーなしskip、`-m deepl`、CI除外 | 1 |

バックエンド合計: ユニット83件(CI対象)+ integration 1件 + deepl 1件(いずれもローカル)。
