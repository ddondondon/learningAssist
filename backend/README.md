# learningAssist backend

英語音声(16kHz mono PCM16)をWebSocketで受け取り、VAD区切り → ASR → 翻訳 を経て
`transcript` イベント(JSON)を返すFastAPIバックエンド。

仕様は `../docs/` 配下(spec.md / architecture.md / interfaces.md / test-plan.md)を正とする。

## パッケージ管理の選定理由

**pip + venv** を採用。

- 開発機に追加ツールのインストールが不要(Python標準機能のみで完結)
- 依存関係が少なく、lockファイルによる厳密な再現性よりもセットアップの単純さを優先
- 将来、依存が複雑化した場合は `uv` への移行を検討する(pyproject.tomlベースのため移行コストは小さい)

## セットアップ

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate

# ユニットテストのみ(CI相当。mlx-whisper / torch 不要)
pip install -e ".[dev]"

# ローカル実行・統合テスト用(macOSのみ)
pip install -e ".[dev,local]"
```

## テスト実行

```bash
# ユニットテスト(CI対象。デフォルトで統合テストは除外される)
pytest

# 統合テスト(ローカルのみ。tests/fixtures/ にWAVが必要。[local] のインストールが必要)
pytest -m integration -s --log-cli-level=INFO

# DeepL実接続テスト(.envにDEEPL_API_KEYが必要。未設定ならskip)
pytest -m deepl
```

## サーバー起動

```bash
# .env の内容(DEEPL_API_KEY等)を読み込んで起動する
uvicorn app.main:app --host 127.0.0.1 --port 8000 --env-file .env
```

起動時にASRウォームアップ(無音1秒の推論)がバックグラウンドで走り、
初回セグメントの遅延を解消する。DeepL構成では起動時とセッション停止時に
公式usage(累計使用量)をログ出力する。

エンティティ情報カード(スライス④)は `.env` に `ANTHROPIC_API_KEY` を設定すると
有効になる(未設定時はカードなしで字幕機能のみ動作)。セッション停止時に
LLM呼び出し回数・入力文字数をログに集計する。

## WAV流し込み(スライス①の動作確認)

```bash
python scripts/send_wav.py tests/fixtures/<file>.wav
```

16kHz・モノラル・PCM16のWAVを実時間相当の250msチャンクで `/ws/audio` に送信し、
受信した `transcript` イベントを標準出力に整形表示する。

## 環境変数

`.env.example` を `.env` にコピーして使用する(スライス①では秘密情報なし)。
