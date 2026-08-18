# プログラム構成ツリー(スライス②完了時点)

初学者向けの注釈付きプログラム構成図。バックエンドはスライス①で作成(②では無変更)、
フロントエンドはスライス②で新規構築。【②新規】【②更新】は今回スライスでの変更を示す。

```
learningAssist-main/
├── CLAUDE.md                          # プロジェクト規約書【②更新: 型同期ルール・乖離ゼロ運用を追記】
├── .gitignore                         # Gitに含めないファイルの指定(.envや仮想環境など)
├── .github/workflows/
│   └── ci.yml                         # 自動テストの設定【②更新: フロント用の検査ジョブを追加。
│                                      # pushのたびにbackendとfrontendの両方を検査】
│
├── docs/                              # 仕様書・設計書一式(プロジェクトの「正」)
│   ├── spec.md                        # 要件定義書【②更新: §8スライス②詳細要件を追記】
│   ├── architecture.md                # アーキテクチャ設計書(どういう構造で作るか)
│   ├── interfaces.md                  # インターフェース仕様書【②更新: 音声処理の分担を明確化】
│   ├── test-plan.md                   # テスト計画書【②更新: 結合テストのチェックリスト8項目に更新】
│   ├── ui-design.md                   # 画面設計書【②新規】(ワイヤーフレーム・画面項目・状態遷移)
│   ├── slice1-instructions.md         # スライス①のClaude Code向け作業指示書
│   ├── slice2-instructions.md         # スライス②の作業指示書【②新規】
│   └── generated/                     # 実装後にソースから逆生成した内部説明書
│       ├── slice1-internal.md         # ①の内部構造(クラス責務・データフロー)
│       └── slice2-internal.md         # ②の内部構造【②新規】
│
├── backend/                           # サーバー側プログラム(①で完成。②では無変更)
│   ├── pyproject.toml                 # 使用ライブラリの一覧表。CI用[dev]とMac専用[local]に分離
│   ├── .env.example                   # 環境設定のひな形(使うASRモデル名など)
│   ├── README.md                      # セットアップ手順・実行手順の説明書
│   │
│   ├── app/                           # アプリケーション本体
│   │   ├── main.py                    # 起動の入口(受付・人事)。アプリを組み立て、WebSocketの
│   │   │                              # 接続受付を行う。部品の差し替え(本物/替え玉)もここで解決
│   │   ├── ws/
│   │   │   └── messages.py            # やり取りするデータの「型」の定義。字幕イベントや
│   │   │                              # エラー通知の形式が正しいかを自動チェックする
│   │   ├── pipeline/                  # 音声→字幕の流れ作業を担う部品群
│   │   │   ├── ring_buffer.py         # 音声の一時保管場所。容量を超えたら古い順に捨てる
│   │   │   ├── segmenter.py           # 音声にハサミを入れる係。「喋っている確率」をもとに
│   │   │   │                          # 無音で区切り、長すぎたら9秒で強制カット
│   │   │   ├── silero.py              # 「喋っている確率」を判定する本物のAI(Silero VAD)の接続部
│   │   │   ├── finalize.py            # 文の完成判定係。ピリオド等で終わったら「確定」と判断
│   │   │   └── pipeline.py            # 流れ作業全体の監督。各部品を順に呼び、字幕イベントを
│   │   │                              # 発行する。処理速度の記録もここで取る
│   │   ├── asr/                       # 文字起こし係
│   │   │   ├── base.py                # 文字起こし係の「役割定義」(こういう入出力であること)
│   │   │   ├── mlx_whisper_asr.py     # 本物の実装(Whisper)。Mac専用なので必要時のみ読み込む
│   │   │   └── fake.py                # テスト用の替え玉。決まった文字列を返すだけ
│   │   └── translate/                 # 翻訳係
│   │       ├── base.py                # 翻訳係の「役割定義」+翻訳文字数のカウント規約
│   │       └── fake.py                # テスト用の替え玉。頭に[JA]を付けて返すだけ
│   │                                  # (本物のDeepL版はスライス③で追加予定)
│   ├── scripts/
│   │   └── send_wav.py                # ブラウザの代役スクリプト。WAVを0.25秒ずつ実時間で送り、
│   │                                  # 返ってくる字幕を表示(サーバー単体の検証用に②以降も維持)
│   └── tests/                         # pytestによる自動テスト一式
│       ├── fixtures/
│       │   ├── news.wav               # テスト用音声(VOAニュース60秒、パブリックドメイン)
│       │   └── README.md              # 音声の出典と作り直し方のメモ
│       ├── test_ring_buffer.py        # 保管場所の検査(入れた音声がそのまま取り出せるか等)
│       ├── test_segmenter.py          # ハサミ係の検査(無音で切れるか、9秒で強制カットされるか)
│       ├── test_finalize.py           # 文完成判定の検査(ピリオド・次の発話・無音2秒の各ルール)
│       ├── test_messages.py           # データ型の検査(不正な形式のデータを弾けるか)
│       ├── test_fakes.py              # 替え玉自体の検査(替え玉が約束通り動くか)
│       ├── test_pipeline.py           # 流れ作業全体の検査(替え玉を使い、音声投入→暫定字幕→
│       │                              # 確定字幕の順で出てくるか。失敗時の挙動も)
│       ├── test_ws_audio.py           # 接続窓口の検査(2人目の接続を断れるか等)
│       ├── test_no_heavy_imports.py   # 「重いAIモデルをうっかり読み込まない作り」自体の検査
│       └── test_integration_wav.py    # 通し検査(本物のWhisperで60秒WAVを処理。ローカル専用)
│
└── frontend/                          # 画面側プログラム【②で新規構築】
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
    │   ├── events.ts                  # 受信データの検品係。サーバーから届いたJSONが正しい
    │   │                              # 形式か確認し、壊れたデータや未知の種類を弾く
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
        ├── audio.test.ts              # 音声変換の検査(境界値・頭打ち・間引き後の長さ・
        │                              # 44.1kHzのような割り切れない比率)12件
        ├── events.test.ts             # 検品係の検査(正しいデータは通し、壊れたデータは
        │                              # 弾けるか)9件
        ├── subtitles.test.ts          # 掲示板ルールの検査(差し替え・行数上限・再開時のID衝突
        │                              # 防止など。実機で見つけたバグの再発防止テスト含む)25件
        └── elapsed.test.ts            # 経過時間計算の検査 4件
```

## 構造の読み方(2つのポイント)

**1. `app/` と `lib/` の分離は「テストできる部分を厚くする」工夫。**
`lib/` は「入力を渡すと結果が返るだけの普通の関数」で、ブラウザなしで動くためVitestで
全件自動検査できる。`app/` はブラウザ機能(タブ共有・AudioWorklet・WebSocket・画面描画)
との橋渡しで、ここは自動検査せず手動結合テストで確認する分担。テストファイルは `lib/` と
1:1対応しており、バックエンド(実装とテストが1:1)と同じ構成が守られている。

**2. データの流れは「行き」と「帰り」の2本道。**
- 行き(音の道): `pcm-processor.js`(集める)→ `lib/audio.ts`(変換)→ `useCaptureSession.ts`(送る)
- 帰り(字幕の道): `useCaptureSession.ts`(受る)→ `lib/events.ts`(検品)→ `lib/subtitles.ts`(掲示板更新)→ `SubtitleStream.tsx`(描く)

進行役 `useCaptureSession.ts` が両方の道の結節点となる。

より技術的な詳細は `docs/generated/slice1-internal.md` / `slice2-internal.md` を参照。
