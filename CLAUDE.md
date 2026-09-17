# CLAUDE.md — learningAssist プロジェクト規約

英語YouTubeライブ配信をリアルタイムで文字起こし・日本語翻訳し、言及された人物・トピックの情報カードを表示するWebアプリ。

## 最重要ルール

1. **docs/ が正**。仕様・設計に関する判断は `docs/spec.md`、`docs/architecture.md`、`docs/interfaces.md` を正とする。実装と乖離が生じたら、まずどちらが正しいかを人間に確認する。
2. **テストファースト**。実装前に必ずテストコードを書く。「テスト作成 → テスト実行(失敗を確認) → 実装 → テスト実行(成功を確認)」の順を守る。
3. **ASR・翻訳は必ず抽象インターフェース経由**で利用する。`docs/interfaces.md` の `ASREngine` / `Translator` に対して実装し、パイプラインコードから具象実装(mlx-whisper、DeepL)を直接importしない。
4. **機能スライス単位で反復**する。全機能を一度に作らない。現在のスライスは `docs/spec.md` の「開発スライス」節を参照。

## 開発工程(各スライスで繰り返す)

1. 要件定義: 自然言語でやりたいことを定義(差分をspec.mdに追記)。必要なら非機能要件も。
2. 基本設計: 機能に必要な設計書のみ作成(WebSocketメッセージ仕様、データフロー図、状態遷移表、インターフェース定義書など)
3. テスト計画: 各テストレベルで何を確認するか整理(`docs/test-plan.md`)
4. 実装(ユニットテスト含む): テストコード作成 → 失敗 → ソースコード作成 → 成功
   - 実装後、必要に応じて内部構造理解のための設計書をソースから逆生成し `docs/generated/` に置く
   - スライス完了時点で、docs(仕様・設計書)と実装の乖離がゼロであることを確認する(乖離が残っている場合は解消してからスライス完了とする)
5. 結合テスト: ブラウザを使った手動テスト(手順を `docs/test-plan.md` に記載)
6. システムテスト(該当ある場合): 非機能要件の検証

## 技術スタック

- フロントエンド: Next.js (TypeScript)
- バックエンド: FastAPI (Python 3.11+)
- ASR: mlx-whisper (`small` モデル) — M1 Mac / Metal GPU 前提
- 翻訳: DeepL API(無料枠。現行プラン: API Developer、総量100万文字・月次リセットなし)
- エンティティ抽出: Anthropic API(`claude-haiku-4-5`)+ Wikipedia日本語版 summary API
- 通信: WebSocket(音声はバイナリ、イベントはJSON)
- テスト: pytest(バックエンド)、フロントは純粋関数のみユニットテスト

## テスト戦略の線引き

- **ユニットテスト(pytest, CI対象)**: VADセグメント区切り、文確定判定、メッセージスキーマ検証、エンティティ重複排除、`FakeASR` / `FakeTranslator` を使ったパイプライン検証
- **統合テスト(ローカルのみ、緩いアサーション)**: 既知WAVを流し「期待する単語が含まれる」程度。ASR出力の完全一致を求めない
- **手動結合テスト**: タブ音声キャプチャ、字幕表示、音質確認
- **CI(GitHub Actions)では実モデルを動かさない**。mlx-whisperはmacOS専用のため、CIはFake実装でテストが通る構造を維持する

## ディレクトリ構成(目標)

```
learningAssist/
├── CLAUDE.md
├── docs/
│   ├── spec.md            # 要件定義
│   ├── architecture.md    # アーキテクチャ設計
│   ├── interfaces.md      # WebSocket・抽象IF仕様
│   ├── test-plan.md       # テスト計画
│   └── generated/         # ソースから逆生成した設計書
├── backend/
│   ├── app/
│   │   ├── main.py        # FastAPIエントリポイント
│   │   ├── ws/            # WebSocketエンドポイント
│   │   ├── pipeline/      # バッファ・VAD・セグメント管理
│   │   ├── asr/           # ASREngine抽象IF + mlx-whisper実装 + Fake
│   │   ├── translate/     # Translator抽象IF + DeepL実装 + Fake
│   │   └── entity/        # EntityExtractor/EntityInfoProvider抽象IF + Claude/Wikipedia実装 + Fake
│   └── tests/
└── frontend/
    ├── app/               # Next.js App Router
    ├── lib/               # 純粋関数(ダウンサンプリング等)
    └── public/worklet/    # AudioWorkletプロセッサ
```

## コーディング規約(要点)

- Python: 型ヒント必須。Pydanticでメッセージスキーマを定義し、フロントのTypeScript型と対応させる
- **WebSocketメッセージスキーマ変更時は `backend/app/ws/messages.py` と `frontend/lib/types.ts` の両方を必ず同時更新する**(片側のみの変更を禁止)
- 秘密情報(DeepL APIキー等)は `.env` で管理し、コミットしない(`.env.example` を用意)
- コミット前に対象スライスのユニットテストが全て通ること
