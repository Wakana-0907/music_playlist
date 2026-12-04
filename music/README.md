# music：地図の場所 → おすすめの曲

地図（`檜野/`）で押した場所から、合う曲を選びます。
選んだ曲には、いろいろな音楽アプリで聴くためのリンクを付けます。
画面の仕組み（Streamlit / Flask）には依存しないので、どの画面からでも同じように呼べます。

## 使い方

```python
from music.for_place import recommend_for_place

result = recommend_for_place(picked)  # picked は地図から返ってきた辞書（name, lat, lon, kind, subclass, layer）
result["context"]  # {"place_type": "公園・自然", "weather": "晴れ", "time_of_day": "夕方", "place_name": "牡丹町公園"}
result["moods"]    # [{"tag": "穏やか", "score": 2}, ...]
for song in result["songs"]:   # 最大5曲
    song["title"], song["artist"], song["reason"]
    song["links"]    # [{"service": "spotify", "label": "Spotify", "url": "...", "direct": True}, ...] 全アプリ分
    song["players"]  # {"youtube_embed": ..., "spotify_embed": ..., "apple_preview": ...}（無ければ None）
```

## 対応している音楽アプリ

YouTube、YouTube Music、Spotify、Apple Music、Amazon Music、LINE MUSIC、SoundCloud、Deezer

- 曲のページが分かっていれば、その曲へ直接リンクします（`direct: True`）
- 分かっていなければ「曲名 アーティスト名」で検索した結果のページへリンクします（`direct: False`）。なので、どのアプリでも必ずリンクが出ます
- アプリを増やすときは `links.py` の `SERVICES` に1行足します

## ファイル

| ファイル | 役割 | 元 |
| --- | --- | --- |
| `for_place.py` | つなぎ役。画面から呼ぶ入口 | 新規 |
| `place_kind.py` | 地図の分類（park など）→ 場所の種類（公園・自然 など） | 新規 |
| `links.py` | 音楽アプリへのリンクと再生用の情報 | 新規 |
| `fill_links.py` | Apple Music・Deezer の曲ページを自動で探して `song_links.csv` を埋める道具 | 新規 |
| `recommender.py` | 状況 → ムードタグ → 曲を選んで理由を付ける | soundspot から |
| `context.py`、`weather.py`、`places.py` | 時間帯・天気・場所の種類の一覧 | soundspot から |
| `data/songs.csv` | 曲の一覧（今はサンプル10曲） | soundspot から |
| `data/rules.json` | 状況ごとのムードの点数 | soundspot から |
| `data/song_links.csv` | 各アプリの曲ページの URL（空欄でよい） | 新規 |

## 曲のリンクを埋める

`data/songs.csv` に本物の曲を入れたら、リポジトリのフォルダ（music_playlist）で次を実行します。

```bash
python -m music.fill_links
```

- キー不要の無料 API（iTunes 検索・Deezer 検索）で探し、アーティスト名が一致した曲だけを書きます
- 手で書いた URL は上書きしません
- Spotify・Amazon Music・LINE MUSIC・SoundCloud はキー（開発者登録）が必要か、検索 API が無いため自動では埋めません。曲ページの URL を `song_links.csv` に手で貼るか、検索リンクのままにします
- YouTube と YouTube Music は `songs.csv` の `youtube_id` を使います

## テスト

リポジトリのフォルダ（music_playlist）で次を実行し、全部 passed になることを確認します。

```bash
pytest music
```
