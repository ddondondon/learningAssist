# テストフィクスチャ

## news.wav

- 内容: マイアミのパラドックス美術館(錯視アート)を紹介する英語ニュース(60秒)
- 出典: VOA(Voice of America)ニュース。**パブリックドメイン**のためリポジトリにコミット可
- 形式: 16kHz・モノラル・PCM16(spec.md §7 の入力仕様)
- 統合テスト(`tests/test_integration_wav.py`)の期待キーワード:
  `museum` / `illusion` / `optical` / `miami`

### 再生成手順

元動画・音声ファイルから以下で変換する:

```bash
ffmpeg -i input.mp4 -vn -ar 16000 -ac 1 -c:a pcm_s16le news.wav
```
