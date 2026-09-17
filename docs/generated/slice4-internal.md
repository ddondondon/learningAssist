# スライス④ 内部設計書(ソースから逆生成)

生成日: 2026-09-17(コミット `0cec88f` 時点の実装より)。
本書は実装の内部構造理解のための逆生成ドキュメント。仕様の正は `docs/` 直下の各文書。

## 1. スライス④で追加・変更されたモジュール

```
backend/app/
├── entity/                 【新規】エンティティワーカー一式
│   ├── base.py             ExtractedEntity / EntityInfo / EntityExtractor / EntityInfoProvider(抽象IF)
│   ├── claude.py           ClaudeExtractor(anthropic SDK、構造化出力、コストカウンタ)
│   ├── wikipedia.py        WikipediaProvider(summary API、原語フォールバック)
│   ├── select.py           resolve_extractor(EXTRACTOR設定、フェイルファスト)
│   ├── worker.py           EntityWorker(バッファ・重複排除・非同期発行)+ normalize_name
│   └── fake.py             FakeExtractor / FakeInfoProvider
├── ws/messages.py          【変更】EntityEvent新スキーマ、entity_failedコード
└── main.py                 【変更】EXTRACTOR起動時検証、セッション配線(tee/flush/コストログ)

frontend/
├── lib/types.ts, events.ts 【変更】新entityスキーマ・entity_failed(messages.pyと同時更新)
├── lib/entities.ts         【新規】カード状態リデューサ
├── lib/subtitles.ts        【変更】entity_failedを字幕から除外(C-7)
├── app/useCaptureSession.ts【変更】エンティティ状態のtee・セッションクリア
└── app/components/EntityPanel.tsx 【変更】カードUI本実装
```

## 2. データフロー(エンティティ経路)

```
TranscriptionPipeline ──final確定──▶ emit_with_entity_tee(main.py)
                                        │  (WebSocket送信後にteeする。字幕を遅延させない)
                                        ▼
                             EntityWorker.add_final(text, start, end)  ※非ブロッキング
                                        │  バッファ(音声30秒 or 600文字で1バッチ)
                                        ▼ create_task(非同期)
                             EntityExtractor.extract(バッチ文, 既出リスト[原語])
                                        │  ExtractionError → バッチ破棄 + entity_failed
                                        ▼
                             正規化した原語nameで既出判定(セッション内1回)
                                        ▼
                             EntityInfoProvider.lookup(name_ja → 404なら原語で再検索)
                                        │  LookupError → 当該エンティティのみスキップ
                                        ▼
                             EntityEvent(ent-N)をemit ──▶ フロントのカード欄
```

## 3. 主要な設計判断

- **字幕非遅延の構造的担保**: teeは送信後のフック、ワーカーは `add_final`(同期・即時リターン)+ `create_task`。抽出・情報取得のawaitは字幕パイプラインと完全に分離
- **重複排除キー**: `normalize_name(原語name)`(casefold・空白正規化・末尾記号除去)。name_jaはLLM出力の表記ゆれがあるため主キーにしない。LLMへの既出リスト提示も原語
- **表記ゆれ対策**: WikipediaProviderは name_ja 404時に原語で1回再検索し、解決時は `wikipedia fallback resolved` をINFOログに記録(name_ja品質の実態把握用)
- **entity_failedの通知抑制**: 連続失敗は1回のみ通知するフラグ制。抽出成功でリセット。抽出失敗=バッチ破棄、情報取得失敗=当該エンティティのみスキップ
- **コスト暴走防止**: 空バッファでは抽出を呼ばない。1バッチ=LLM1呼び出し。SDK自動リトライ無効(max_retries=0)。セッション停止時に呼び出し回数・入力文字数を集計ログ
- **HTTPモック**: ClaudeExtractorはanthropic SDKに `http_client` 注入(SDKのHTTP層は httpx2)。WikipediaProviderは httpx transport注入。いずれもCI・キー不要
- **フロントのカードスコープ**: セッション内(再開時に `startNewEntitySession` でクリア)。entity_failed は字幕ストリームに出さずカード欄の注意行のみ(C-7)

## 4. セッションライフサイクルへの組み込み(main.py)

| タイミング | 処理 |
|---|---|
| create_app | `EXTRACTOR` / `ANTHROPIC_API_KEY` の検証(フェイルファスト)。暗黙fake時は警告ログ |
| start受信 | セッション用の抽出係・情報取得係を実体化(遅延解決)し、EntityWorker生成。emitをteeでラップ |
| stop受信 | pipeline.finish() → worker.flush()(残バッファ処理・タスク完了待ち)→ コスト集計ログ → リソースaclose |
| 切断 | worker.abort()(実行中タスクcancel)→ リソースaclose。emit失敗はワーカー内で握りつぶし |

## 5. テスト構成との対応(④追加分)

| テストファイル | 対象 | 件数 |
|---|---|---|
| test_entity_worker.py | バッファ駆動・重複排除(name_jaゆれ含む)・非ブロッキング・entity_failed | 14 |
| test_entity_extractor_claude.py | SDK+httpx2 MockTransport: 組み立て・検品・エラー・カウンタ | 7 |
| test_entity_wikipedia.py | URL/UA・リダイレクト・原語フォールバック(ログ)・情報なし・失敗 | 6 |
| test_extractor_select.py | 選択ロジック+create_appフェイルファスト | 8 |
| test_ws_entity.py | 字幕の後にentity・抽出失敗でも字幕無影響 | 2 |
| test_messages.py(改訂) | 新entityスキーマ・entity_failed | +4 |
| test_anthropic_live.py / test_wikipedia_live.py | 実接続(-m anthropic / -m wikipedia、CI除外) | 1+2 |
| フロント: entities.test.ts ほか | カード規則・新スキーマ検品・C-7除外 | +14 |

バックエンド合計: ユニット121件(CI対象)+ 実接続マーカー5件(ローカル)。フロント64件。
