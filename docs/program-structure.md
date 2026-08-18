# プログラム構成ツリー(スライス③完了時点)

初学者向けの注釈付きプログラム構成図。バックエンドはスライス①で作成し、③で翻訳の
本組み込み(DeepL)と遅延改善を追加。フロントエンドはスライス②で新規構築(③では無変更)。
【③新規】【③更新】は今回スライスでの変更を示す。

```
learningAssist-main/
├── CLAUDE.md                          # プロジェクト規約書(開発工程・技術スタック・テスト戦略)
├── .gitignore                         # Gitに含めないファイルの指定(.envや仮想環境など)
├── .github/workflows/
│   └── ci.yml                         # 自動テストの設定。pushのたびにbackendとfrontendの両方を
│                                      # 検査【③更新: DeepL実接続テストをCI除外に追加】
│
├── docs/                              # 仕様書・設計書一式(プロジェクトの「正」)
│   ├── spec.md                        # 要件定義書【③更新: §9スライス③詳細要件、コスト要件の
│   │                                  # 書き換え(DeepLプラン体系変更の反映)】
│   ├── architecture.md                # アーキテクチャ設計書【③更新: 翻訳の残量管理方針】
│   ├── interfaces.md                  # インターフェース仕様書【③更新: §5設定値表、quota_warning
│   │                                  # 発火条件、finalイベント順序非保証、フェイルファスト仕様】
│   ├── test-plan.md                   # テスト計画書【③更新: §2に③のユニットテスト項目、
│   │                                  # §3に実接続テストの扱い、§4に③の結合チェック】
│   ├── ui-design.md                   # 画面設計書(ワイヤーフレーム・画面項目・状態遷移)
│   ├── program-structure.md           # 本書(スライス横断の現在構成。恒常ドキュメント)
│   ├── slice1-instructions.md         # スライス①の作業指示書
│   ├── slice2-instructions.md         # スライス②の作業指示書
│   ├── slice3-instructions.md         # スライス③の作業指示書【③新規】
│   └── generated/                     # 実装後にソースから逆生成した内部説明書(経緯記録)
│       ├── slice1-internal.md         # ①の内部構造(クラス責務・データフロー)
│       ├── slice2-internal.md         # ②の内部構造
│       └── slice3-internal.md         # ③の内部構造【③新規】
│
├── backend/                           # サーバー側プログラム(①で作成、③で翻訳・遅延改善)
│   ├── pyproject.toml                 # 使用ライブラリの一覧表【③更新: httpxを本体依存へ、
│   │                                  # DeepL実接続テスト用のdeeplマーカーを追加】
│   ├── .env.example                   # 環境設定のひな形【③更新: TRANSLATOR / DEEPL_API_KEY /
│   │                                  # QUOTA_WARNING_RATIO を追加。APIキーは.envに置きコミット禁止】
│   ├── README.md                      # セットアップ・実行手順【③更新: --env-file起動、deeplテスト】
│   │
│   ├── app/                           # アプリケーション本体
│   │   ├── main.py                    # 起動の入口(受付・人事)【③更新: 起動時に設定を検証して
│   │   │                              # 設定ミスなら即失敗(フェイルファスト)。起動時ウォームアップと
│   │   │                              # usageログ、キャプチャ開始時のquota警告(1セッション1回)】
│   │   ├── ws/
│   │   │   └── messages.py            # やり取りするデータの「型」の定義(字幕・エラー通知の形式)
│   │   ├── pipeline/                  # 音声→字幕の流れ作業を担う部品群
│   │   │   ├── ring_buffer.py         # 音声の一時保管場所。容量を超えたら古い順に捨てる
│   │   │   ├── segmenter.py           # 音声にハサミを入れる係。「喋っている確率」をもとに
│   │   │   │                          # 無音で区切り、長すぎたら9秒で強制カット
│   │   │   ├── silero.py              # 「喋っている確率」を判定する本物のAI(Silero VAD)の接続部
│   │   │   ├── finalize.py            # 文の完成判定係【③更新: 確定待ちの有無を外から見られる
│   │   │   │                          # ようにした(タイマー予約のため)】
│   │   │   ├── scheduler.py           # 目覚まし時計係【③新規】。「◯秒後にこれを実行」の予約を
│   │   │   │                          # 抽象化。テストでは針を手で進められる偽時計に差し替え、
│   │   │   │                          # 本番はasyncioの本物のタイマーを使う
│   │   │   └── pipeline.py            # 流れ作業全体の監督【③更新: 音声が止まっても無音2秒で
│   │   │                              # 確定するタイマー予約と、翻訳を別レーン(非同期タスク)に
│   │   │                              # 逃がして文字起こしを待たせない仕組み】
│   │   ├── asr/                       # 文字起こし係
│   │   │   ├── base.py                # 文字起こし係の「役割定義」
│   │   │   ├── mlx_whisper_asr.py     # 本物の実装(Whisper)。Mac専用なので必要時のみ読み込む
│   │   │   ├── warmup.py              # 準備運動係【③新規】。起動時に無音1秒を1回処理させ、
│   │   │   │                          # モデルの読み込みを先に済ませる(初回50秒遅延の解消)
│   │   │   └── fake.py                # テスト用の替え玉。決まった文字列を返すだけ
│   │   └── translate/                 # 翻訳係
│   │       ├── base.py                # 翻訳係の「役割定義」+翻訳文字数のカウント規約
│   │       ├── deepl.py               # 本物の実装【③新規】。DeepL APIで英→日翻訳。公式の
│   │       │                          # 累計使用量(usage)も取得でき、quota判定は上限値
│   │       │                          # (character_limit)を分母にする(50万等の決め打ち禁止)
│   │       ├── select.py              # 翻訳係の人選ロジック【③新規】。設定と鍵の有無から
│   │       │                          # deepl/fakeを選ぶ。「deepl指定なのに鍵なし」は起動時エラー
│   │       └── fake.py                # テスト用の替え玉。頭に[JA]を付けて返すだけ
│   ├── scripts/
│   │   └── send_wav.py                # ブラウザの代役スクリプト。WAVを0.25秒ずつ実時間で送り、
│   │                                  # 返ってくる字幕を表示(サーバー単体の検証用)
│   └── tests/                         # pytestによる自動テスト一式(ユニット83件)
│       ├── fixtures/
│       │   ├── news.wav               # テスト用音声(VOAニュース60秒、パブリックドメイン)
│       │   └── README.md              # 音声の出典と作り直し方のメモ
│       ├── test_ring_buffer.py        # 保管場所の検査
│       ├── test_segmenter.py          # ハサミ係の検査(無音で切れるか、9秒で強制カットか)
│       ├── test_finalize.py           # 文完成判定の検査(ピリオド・次の発話・無音2秒)
│       ├── test_messages.py           # データ型の検査(不正な形式を弾けるか)
│       ├── test_fakes.py              # 替え玉自体の検査
│       ├── test_pipeline.py           # 流れ作業全体の検査(替え玉使用)
│       ├── test_pipeline_slice3.py    # ③の検査【③新規】(偽時計で無音2秒確定、遅い翻訳でも
│       │                              # 後続の文字起こしが止まらないこと)
│       ├── test_deepl.py              # DeepL係の検査【③新規】(通信は偽物に差し替え、リクエストの
│       │                              # 組み立て・失敗時の振る舞い・使用量解釈を検査。鍵不要)
│       ├── test_deepl_live.py         # DeepL実接続の検査【③新規】(鍵がある場合のみローカル実行)
│       ├── test_translator_select.py  # 人選ロジックの検査【③新規】(起動時エラーのタイミング含む)
│       ├── test_warmup.py             # 準備運動係の検査【③新規】
│       ├── test_ws_quota.py           # quota警告の検査【③新規】(閾値超過で1セッション1回)
│       ├── test_ws_audio.py           # 接続窓口の検査(2人目の接続を断れるか等)
│       ├── test_no_heavy_imports.py   # 「重いAIモデルをうっかり読み込まない作り」自体の検査
│       └── test_integration_wav.py    # 通し検査(本物のWhisperで60秒WAVを処理。ローカル専用)
│
└── frontend/                          # 画面側プログラム(②で新規構築。③では無変更)
    ├── package.json                   # 使用ライブラリの一覧表(Pythonのpyproject.tomlに相当)
    ├── package-lock.json              # ライブラリの正確なバージョンの記録(再現性の担保)
    ├── tsconfig.json                  # TypeScriptの文法チェック設定
    ├── vitest.config.ts               # テスト実行ツールVitestの設定
    ├── eslint.config.mjs              # コードの書き方チェック(リント)の設定
    ├── next-env.d.ts                  # Next.jsが自動生成する型定義(触らないファイル)
    ├── .env.example                   # 環境設定のひな形(サーバーの接続先URL)
    ├── README.md                      # セットアップ手順・ミュート挙動の実機確認結果の記録
    │
    ├── app/                           # 画面の本体(Next.js)
    │   ├── layout.tsx                 # 全ページ共通の枠組み(HTMLの土台)
    │   ├── globals.css                # 全体共通の見た目の定義
    │   ├── page.tsx                   # メイン画面。部品を並べ、useCaptureSessionと繋ぐ
    │   ├── page.module.css            # メイン画面のレイアウト(左右分割の右半分幅を想定)
    │   ├── useCaptureSession.ts       # 【心臓部】キャプチャ全体の進行役。開始ボタン→タブ共有
    │   │                              # →音声変換→WebSocket送信→受信イベントを掲示板へ反映、
    │   │                              # という一連の段取りと後片付け(トラック停止等)を管理。
    │   │                              # バックエンドのpipeline.py(監督役)に相当する結節点
    │   └── components/                # 画面の部品(見た目担当)
    │       ├── Header.tsx             # ヘッダー(開始/停止ボタン、接続状態ランプ、経過時間)
    │       ├── Header.module.css      # ヘッダーの見た目
    │       ├── SubtitleStream.tsx     # 字幕ストリーム(自動スクロール、「最新へ」ボタン、
    │       │                          # interim薄色/final通常色+JA行の描き分け)
    │       ├── SubtitleStream.module.css  # 字幕の見た目(薄色・赤帯などの色定義)
    │       ├── EntityPanel.tsx        # 関連情報欄(スライス④用の空き枠。「準備中」表示)
    │       └── EntityPanel.module.css # 関連情報欄の見た目
    │
    ├── lib/                           # 純粋関数置き場(ブラウザなしでテストできるロジック)
    │   ├── types.ts                   # サーバーとやり取りするデータの型定義。バックエンドの
    │   │                              # messages.pyと1:1対応(変更時は両方同時更新の規約)
    │   ├── audio.ts                   # 音声変換係。実サンプルレート→16kHzへの間引きと、
    │   │                              # 小数波形→整数PCM16への変換(範囲外は頭打ち処理)
    │   ├── events.ts                  # 受信データの検品係。届いたJSONの形式確認と不正排除
    │   ├── subtitles.ts               # 字幕掲示板の更新ルール集。interim追加、同一IDのfinal
    │   │                              # 差し替え、エラー赤帯、200行超の古い行破棄、停止→再開の
    │   │                              # 区切り行とID衝突防止、タイムスタンプの累計換算
    │   └── elapsed.ts                 # 経過時間の計算係(停止を挟んだ累計時間)
    │
    ├── public/worklet/
    │   └── pcm-processor.js           # ブラウザの音声処理専用の小部屋(AudioWorklet)。流れて
    │                                  # くる音をモノラルにまとめ、一定量たまるごとにメイン処理へ
    │                                  # 渡すだけ。変換はしない(検査しやすさのため変換は
    │                                  # lib/audio.tsに分離。ビルド対象外の素のJSとして静的配信)
    │
    └── tests/                         # Vitestによる自動テスト(50件)
        ├── audio.test.ts              # 音声変換の検査(境界値・頭打ち・間引き後の長さ)12件
        ├── events.test.ts             # 検品係の検査 9件
        ├── subtitles.test.ts          # 掲示板ルールの検査(差し替え・行数上限・再開時のID衝突
        │                              # 防止など。実機で見つけたバグの再発防止テスト含む)25件
        └── elapsed.test.ts            # 経過時間計算の検査 4件
```

## 構造の読み方(3つのポイント)

**1. `app/` と `lib/` の分離(フロント)は「テストできる部分を厚くする」工夫。**
`lib/` は「入力を渡すと結果が返るだけの普通の関数」で、ブラウザなしで動くためVitestで
全件自動検査できる。`app/` はブラウザ機能との橋渡しで、手動結合テストで確認する分担。

**2. データの流れは「行き」と「帰り」の2本道。**
- 行き(音の道): `pcm-processor.js`(集める)→ `lib/audio.ts`(変換)→ `useCaptureSession.ts`(送る)
- 帰り(字幕の道): `useCaptureSession.ts`(受る)→ `lib/events.ts`(検品)→ `lib/subtitles.ts`(掲示板更新)→ `SubtitleStream.tsx`(描く)

**3. 本物と替え玉の差し替え口(バックエンド)。**
文字起こし(asr/)・翻訳(translate/)・発話検知(silero)・目覚まし時計(scheduler)は、
いずれも「役割定義(抽象IF)」と「本物/替え玉」に分かれている。自動テストとCIは替え玉で
高速・安定に検査し、本物はローカルの統合テスト・実接続テストで確認する。③で加わった
翻訳係の人選(select.py)は起動時に設定を検証し、間違った設定なら起動自体を失敗させる。

より技術的な詳細は `docs/generated/slice1-internal.md` / `slice2-internal.md` /
`slice3-internal.md` を参照。
