# プログラム構成ツリー(スライス④完了時点)

初学者向けの注釈付きプログラム構成図。バックエンドはスライス①で作成、③で翻訳の本組み込みと
遅延改善、④でエンティティ情報カード(LLM抽出+Wikipedia)を追加。フロントエンドは②で新規構築、
④で関連情報欄を本実装。【④新規】【④更新】は今回スライスでの変更を示す。

```
learningAssist-main/
├── CLAUDE.md                          # プロジェクト規約書【④更新: 技術スタックにエンティティ抽出を追記】
├── .gitignore                         # Gitに含めないファイルの指定(.env・仮想環境・計測ログなど)
├── .github/workflows/
│   └── ci.yml                         # 自動テストの設定。pushのたびにbackendとfrontendの両方を
│                                      # 検査【④更新: Anthropic/Wikipedia実接続テストをCI除外に追加】
│
├── docs/                              # 仕様書・設計書一式(プロジェクトの「正」)
│   ├── spec.md                        # 要件定義書【④更新: §10スライス④詳細要件】
│   ├── architecture.md                # アーキテクチャ設計書
│   ├── interfaces.md                  # インターフェース仕様書【④更新: entityスキーマ改訂、
│   │                                  # entity_failed、EXTRACTOR等の設定値、重複排除・フォールバック規約】
│   ├── test-plan.md                   # テスト計画書【④更新: §2に④項目、§3実接続、§4結合チェック、
│   │                                  # §5に1時間システムテスト(熱検証回収)】
│   ├── ui-design.md                   # 画面設計書【④更新: C欄を本実装仕様(C-1〜C-8)に置換】
│   ├── program-structure.md           # 本書(スライス横断の現在構成。恒常ドキュメント)
│   ├── slice1〜4-instructions.md      # 各スライスの作業指示書【④新規: slice4】
│   └── generated/                     # 実装後にソースから逆生成した内部説明書(経緯記録)
│       └── slice1〜4-internal.md      # 各スライスの内部構造【④新規: slice4】
│
├── backend/                           # サーバー側プログラム
│   ├── pyproject.toml                 # 使用ライブラリの一覧表【④更新: anthropic SDKを本体依存に、
│   │                                  # anthropic/wikipediaテストマーカーを追加】
│   ├── .env.example                   # 環境設定のひな形【④更新: EXTRACTOR / ANTHROPIC_API_KEY /
│   │                                  # ANTHROPIC_MODEL / ENTITY_BUFFER_SECONDS を追加】
│   ├── README.md                      # セットアップ・実行手順【④更新: カード機能の有効化条件】
│   │
│   ├── app/                           # アプリケーション本体
│   │   ├── main.py                    # 起動の入口(受付・人事)【④更新: 抽出係の人選と起動時検証、
│   │   │                              # final字幕のワーカーへの受け渡し、停止時のコスト集計ログ】
│   │   ├── ws/
│   │   │   └── messages.py            # やり取りするデータの「型」の定義【④更新: 情報カードの形を
│   │   │                              # 本実装仕様に改訂(日本語名・種別・情報なし対応)】
│   │   ├── pipeline/                  # 音声→字幕の流れ作業(③までで完成。④では無変更)
│   │   │   ├── ring_buffer.py         # 音声の一時保管場所
│   │   │   ├── segmenter.py           # 音声にハサミを入れる係(VAD)
│   │   │   ├── silero.py              # 発話確率を判定する本物のAIの接続部
│   │   │   ├── finalize.py            # 文の完成判定係
│   │   │   ├── scheduler.py           # 目覚まし時計係(無音2秒のタイマー確定)
│   │   │   └── pipeline.py            # 流れ作業全体の監督
│   │   ├── asr/                       # 文字起こし係(mlx-whisper。④では無変更)
│   │   ├── translate/                 # 翻訳係(DeepL。④では無変更)
│   │   └── entity/                    # 関連情報係【④新規】
│   │       ├── base.py                # 抽出係・情報取得係の「役割定義」(抽象IF)
│   │       ├── claude.py              # 抽出の本物実装。Anthropic API(Haiku)で字幕から
│   │       │                          # 人物・組織・トピックを構造化JSONで抜き出す。
│   │       │                          # 呼び出し回数・入力文字数も記録(費用の見える化)
│   │       ├── wikipedia.py           # 情報取得の本物実装。Wikipedia日本語版で要約・画像・
│   │       │                          # 記事URLを取得。日本語名で見つからなければ原語で
│   │       │                          # 1回だけ再検索(表記ゆれ対策。解決したらログに記録)
│   │       ├── select.py              # 抽出係の人選ロジック(鍵なしなら「カードなし」で動く)
│   │       ├── worker.py              # 関連情報の作業班長。字幕を30秒(or600字)ためて1回
│   │       │                          # 抽出し、同じ人物の2枚目カードを防ぎ(原語名で判定)、
│   │       │                          # カードを発行。失敗しても字幕には影響させない
│   │       └── fake.py                # テスト用の替え玉2種
│   ├── scripts/
│   │   └── send_wav.py                # ブラウザの代役スクリプト(サーバー単体の検証用)
│   └── tests/                         # pytestによる自動テスト(ユニット121件+実接続マーカー)
│       ├── fixtures/                  # テスト用音声(VOAニュース60秒)と出典メモ
│       ├── test_ring_buffer.py ほか   # ①〜③のテスト(セグメンタ・確定・パイプライン・
│       │                              # DeepL・quota・ウォームアップ・タイマー等)
│       ├── test_entity_worker.py      # 作業班長の検査【④新規】(ため込み発火・重複防止・
│       │                              # 字幕を待たせないこと・失敗時の振る舞い)
│       ├── test_entity_extractor_claude.py  # 抽出係の検査【④新規】(通信は偽物。鍵不要)
│       ├── test_entity_wikipedia.py   # 情報取得係の検査【④新規】(原語再検索・情報なし変換)
│       ├── test_extractor_select.py   # 人選ロジックの検査【④新規】(設定ミスは起動時に失敗)
│       ├── test_ws_entity.py          # 接続窓口経由の検査【④新規】(カードは字幕の後に届く)
│       └── test_anthropic_live.py / test_wikipedia_live.py  # 実接続の検査【④新規】(ローカル専用)
│
└── frontend/                          # 画面側プログラム
    ├── package.json ほか設定ファイル   # (②で構築。④では無変更)
    ├── app/
    │   ├── page.tsx                   # メイン画面【④更新: 関連情報欄へ状態を接続】
    │   ├── useCaptureSession.ts       # キャプチャ進行役【④更新: カード状態の更新と
    │   │                              # 再開時のクリアを追加】
    │   └── components/
    │       ├── Header.tsx / SubtitleStream.tsx  # (②③のまま)
    │       └── EntityPanel.tsx        # 関連情報欄【④更新: 本実装。カード(名前・種別バッジ・
    │                                  # 要約・サムネイル・Wikipediaリンク)、件数、情報なし表示、
    │                                  # 控えめなエラー注意行】
    ├── lib/                           # 純粋関数置き場(Vitestで全件自動検査)
    │   ├── types.ts                   # 型定義【④更新: 情報カードの新しい形(messages.pyと同期)】
    │   ├── events.ts                  # 受信データの検品係【④更新: 新カード形式の検品】
    │   ├── subtitles.ts               # 字幕掲示板のルール集【④更新: カード系エラーは字幕に
    │   │                              # 出さない(カード欄側で表示)】
    │   ├── entities.ts                # カード掲示板のルール集【④新規】(新着順・上限20枚・
    │   │                              # 重複無視・再開時クリア)
    │   ├── audio.ts / elapsed.ts      # (②③のまま)
    │   └── ...
    ├── public/worklet/pcm-processor.js  # (②のまま)
    └── tests/                         # Vitestによる自動テスト(64件)
        ├── entities.test.ts           # カード掲示板の検査【④新規】9件
        ├── events.test.ts             # 検品係の検査【④更新: 新カード形式】14件
        ├── subtitles.test.ts          # 掲示板ルールの検査【④更新: カード系エラー除外】27件
        └── audio.test.ts / elapsed.test.ts  # (②③のまま)12+4件
```

## 構造の読み方(3つのポイント)

**1. 差し替え口は4系統になった。**
文字起こし(asr/)・翻訳(translate/)・発話検知(silero)・タイマー(scheduler)に加え、④で
関連情報(entity/: 抽出係+情報取得係)が増えた。いずれも「役割定義(抽象IF)」と
「本物/替え玉」に分かれ、自動テストとCIは替え玉・通信モックで鍵なしでも動く。

**2. 字幕が主役、カードは脇役。**
カードの処理(LLM・Wikipedia)は字幕の流れ作業と完全に分離した別タスクで動き、
どれだけ遅くても・失敗しても字幕には影響しない(add_finalは即座に戻る設計)。
費用面も「30秒ためて1回だけ呼ぶ」「空なら呼ばない」「失敗してもリトライしない」で暴走を防ぐ。

**3. データの流れ(カードの道)。**
確定字幕 → ワーカーがため込み → LLMで固有名詞抽出(既出は除外)→ 原語名で重複チェック
→ Wikipediaで要約取得(日本語名→ダメなら原語)→ カードをWebSocketでpush →
画面の「関連情報」欄に新着順で表示。

より技術的な詳細は `docs/generated/slice1〜4-internal.md` を参照。
