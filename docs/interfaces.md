# インターフェース仕様書 — learningAssist

## 1. WebSocket仕様

### 1.1 エンドポイント

- `ws://<host>/ws/audio`
- 同時接続: 1(シングルユーザー前提。2本目の接続は拒否またはエラーイベント)

### 1.2 上り(クライアント → サーバー)

- **バイナリフレーム**: 音声チャンク
  - フォーマット: PCM16(リトルエンディアン)、16kHz、モノラル
  - チャンク長: 250ms 目安(= 8000バイト)。厳密な固定長は要求しない
- **テキストフレーム**: 制御メッセージ(JSON)

```json
{ "type": "start", "sample_rate": 16000, "channels": 1, "format": "pcm16" }
{ "type": "stop" }
```

### 1.3 下り(サーバー → クライアント)— JSONイベント

#### transcript イベント

```json
{
  "type": "transcript",
  "id": "seg-42",
  "state": "interim",
  "en": "The president announced today that...",
  "ja": null,
  "start": 123.4,
  "end": 128.9
}
```

| フィールド | 型 | 説明 |
|---|---|---|
| type | "transcript" | 固定 |
| id | string | セグメントID。`seg-<連番>`。フロントはこれをキーに差し替え表示 |
| state | "interim" \| "final" | 状態遷移表(§3)参照 |
| en | string | 英語テキスト |
| ja | string \| null | 日本語訳。final時のみ非null(翻訳失敗時はfinalでもnull+errorフィールド) |
| start / end | number | セッション開始からの秒(音声タイムスタンプ) |

**イベント順序について(スライス③)**: 翻訳は非同期実行のため、**finalイベントの発火順序は保証しない**。翻訳待ちの間に後続セグメントのinterim/finalが先行することがある。フロントはセグメントID単位の差し替え表示のため影響を受けない。

#### entity イベント(スライス④)

```json
{
  "type": "entity",
  "id": "ent-7",
  "name": "Jerome Powell",
  "name_ja": "ジェローム・パウエル",
  "kind": "person",
  "summary_ja": "米連邦準備制度理事会(FRB)議長。...",
  "thumbnail_url": "https://upload.wikimedia.org/...",
  "source": { "title": "Wikipedia", "url": "https://ja.wikipedia.org/wiki/..." },
  "first_mentioned_at": 130.2
}
```

| フィールド | 型 | 説明 |
|---|---|---|
| id | string | `ent-<連番>` |
| name | string | 原語名(抽出結果) |
| name_ja | string | 日本語名(LLM抽出。Wikipedia検索キーと主表示に使用)。**適切な日本語名がない場合は原語をそのまま入れる**(不自然な創作カタカナを防ぐため。LLMプロンプトにも同旨を指示する) |
| kind | "person" \| "org" \| "topic" | 種別(④で確定) |
| summary_ja | string \| null | Wikipedia要約。**情報なしカードの場合は null** |
| thumbnail_url | string \| null | サムネイル画像URL(なければ null) |
| source | { title, url } \| null | 情報源リンク(④はWikipedia記事)。情報なし時は null |
| first_mentioned_at | number | 初出のセッション秒 |

#### error イベント

```json
{ "type": "error", "code": "asr_failed", "message": "...", "recoverable": true }
```

エラーコード: `asr_failed` / `translate_failed` / `quota_warning`(DeepL残量逼迫) / `busy`(2本目接続拒否) / `entity_failed`(エンティティ抽出・情報取得の失敗。スライス④)

`recoverable` の定義: **この接続のセッションを継続できるか**。`true` なら当該イベントの影響は局所的(セグメント単位)で、クライアントは接続を維持してよい。`false` ならこの接続では継続できない(サーバーは接続を閉じる)。

| code | recoverable | 説明 |
|---|---|---|
| asr_failed | true | 当該セグメントは破棄されるが、後続セグメントの処理は継続する |
| translate_failed | true | 当該セグメントは `final(ja=null)` で確定し、後続の翻訳は継続する |
| quota_warning | true | DeepL無料枠の残量警告。字幕処理は継続する |
| busy | false | 同時接続1の制限により接続拒否。サーバーは送信後に接続を閉じる |
| entity_failed | true | エンティティ抽出・情報取得の失敗。該当バッチは破棄されるが字幕処理・後続バッチは継続する。フロントはカード欄側に控えめに表示(字幕ストリームには出さない)。同一セッション内の連続失敗は1回のみ通知 |

**`quota_warning` の発火条件(スライス③)**: DeepL usage APIから取得した公式の累計使用量が、`character_limit`(usage APIが返す上限。現行プラン: API Developer、総量100万文字・月次リセットなし)×閾値(デフォルト0.8。`QUOTA_WARNING_RATIO` で設定)を超えている場合に発火する。上限値はハードコードせず、常にusage APIの値を分母に使う。通知は**1セッション(start〜stop)につき1回**のみ。

## 2. バックエンド抽象インターフェース(Python)

パイプラインは以下のIFのみに依存する。具象実装を直接importしない。

```python
from typing import Protocol
from dataclasses import dataclass

@dataclass
class AudioSegment:
    pcm16: bytes          # 16kHz mono PCM16
    start: float          # セッション開始からの秒
    end: float

@dataclass
class ASRResult:
    text: str
    language: str         # "en" 想定

class ASREngine(Protocol):
    async def transcribe(self, segment: AudioSegment) -> ASRResult:
        """キュー投入型: 内部で直列処理し、順に結果を返す。
        将来のワーカー多重化はこのIFの裏側で行う。"""
        ...

class Translator(Protocol):
    async def translate(self, text: str, source: str = "EN", target: str = "JA") -> str: ...

    @property
    def chars_used(self) -> int:
        """累計翻訳文字数(無料枠監視用)"""
        ...
```

### 実装一覧

| IF | 本番実装 | テスト用Fake | 将来候補 |
|---|---|---|---|
| ASREngine | `MlxWhisperASR`(model名を設定値化: small/base) | `FakeASR`(固定文字列や指定シナリオを返す) | `FasterWhisperASR`(CUDA)、ストリーミングASR |
| Translator | `DeepLTranslator` | `FakeTranslator`(例: `"[JA]" + text`) | LLM翻訳 |
| EntityExtractor(④) | `ClaudeExtractor`(Anthropic API、モデルは `ANTHROPIC_MODEL`) | `FakeExtractor`(固定シナリオ。既定は空=カードなし) | — |
| EntityInfoProvider(④) | `WikipediaProvider`(日本語版summary API) | `FakeInfoProvider` | 検索API(Tavily等) |

**WikipediaProviderの検索順(④)**: `name_ja` で検索し(リダイレクト追従)、404なら**原語 `name` で1回だけ再検索**する(表記ゆれ対策。フォールバックで解決した場合はログに記録し、name_ja品質の実態把握に使う)。それでも404なら「情報なし」としてカード自体は発行する。

**エンティティ重複排除(④)**: 既出判定の正規化キーは**原語 `name`**(小文字化・空白正規化等)。`name_ja` は表記ゆれするため主キーにしない。LLMプロンプトへの既出リスト提示も原語ベースで行う。

## 3. セグメント状態遷移表

| 現状態 | イベント | 次状態 | 発火するアクション |
|---|---|---|---|
| (なし) | VADがセグメント切り出し | `recognizing` | ASREngineキューへ投入 |
| recognizing | ASR結果取得 | `interim` | `transcript(state=interim, ja=null)` をpush |
| interim | 文確定判定が成立(*) | `finalizing` | Translatorへ投入 |
| finalizing | 翻訳成功 | `final` | `transcript(state=final, ja=訳文)` をpush |
| finalizing | 翻訳失敗 | `final` | `transcript(state=final, ja=null)` + `error(translate_failed)` をpush |
| recognizing | ASR失敗 | (破棄) | `error(asr_failed, recoverable=true)` をpush |

(*) 文確定判定の初期ルール: セグメントが文末記号(. ! ?)で終わる、または次セグメント到着、または無音2秒継続。詳細はスライス③で精緻化する。

## 4. フロントエンド側の型(TypeScript)

Pydanticモデルと1:1対応させる。スライス②実装時に `frontend/lib/types.ts` として生成し、本書と同期を保つ。

## 5. 設定値(バックエンド環境変数)

`.env` で管理し、`.env.example` に雛形を置く(秘密情報はコミットしない)。

| 変数 | デフォルト | 説明 |
|---|---|---|
| ASR_MODEL | `small` | mlx-whisperのモデル名(small / base) |
| TRANSLATOR | (下記) | 翻訳実装の選択: `deepl` \| `fake`。未指定時は `DEEPL_API_KEY` があれば `deepl`、なければ `fake`(この場合は起動時に警告ログを出す)。**`deepl` 明示かつキー未設定は起動時エラー**(フェイルファスト。設定の検証は起動時、翻訳係の実体化はstart受信時の遅延解決) |
| DEEPL_API_KEY | なし | DeepL APIの認証キー(スライス③以降) |
| QUOTA_WARNING_RATIO | `0.8` | `quota_warning` を発火する使用率閾値(usage APIの `character_limit` に対する割合) |
| EXTRACTOR | (下記) | エンティティ抽出の選択: `claude` \| `fake`。規則はTRANSLATORと同じ: 未指定時は `ANTHROPIC_API_KEY` があれば `claude`、なければ `fake`(起動時警告ログ)。**`claude` 明示かつキー未設定は起動時エラー** |
| ANTHROPIC_API_KEY | なし | Anthropic APIの認証キー(スライス④以降) |
| ANTHROPIC_MODEL | (スパイクで確定) | エンティティ抽出に使うモデル名(Haiku系を既定とする) |
| ENTITY_BUFFER_SECONDS | `30` | エンティティ抽出のfinalテキストバッファ長(秒) |

## 6. 音声処理の規約(フロント)

- AudioWorklet(`public/worklet/pcm-processor.js`。静的配信・ビルド対象外の素のJS)は、Float32音声フレームの取得とモノラル集約・バッファリングのみを担う
- ダウンサンプリング(実サンプルレート → 16kHz。48kHz固定と決め打ちしない)とFloat32 → PCM16変換(クリッピング含む)は、`frontend/lib/` の純粋関数として実装し、主スレッドで実行する
  - 理由: 変換ロジックをユニットテスト対象とするため(test-plan.md §2)、およびWorkletモジュールから `lib/` のTSモジュールをimportできない配信上の制約のため
