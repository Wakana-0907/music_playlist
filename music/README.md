# music：地図の場所 → おすすめの曲

地図（`檜野/`）で押した場所から、合う曲を選びます。
選んだ曲には、YouTube Music・Apple Music・Spotify で聴くためのリンクを付けます。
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

## 曲の選び方（推薦のしくみ）

機械学習は使わず、当てはまる項目ごとに点数を足して、高い順に5曲を選びます。重みは `data/rules.json` の `weights` で変えられます。

| 項目 | 当てはまる条件 | 点数 | 曲の側に書くところ（songs.csv） |
| --- | --- | --- | --- |
| ゆかりの地 | 押した場所が、曲のゆかりの地の範囲内（範囲の2倍までは半分） | 5 | `places`（例：`湘南\|茅ヶ崎`）。場所は `data/landmarks.csv` |
| 季節 | 今の月か季節が当てはまる | 3 | `seasons`（例：`夏` は6〜8月、`7\|8` は7・8月だけ） |
| 時間帯 | 朝（5〜10時）・昼・夕方（16〜19時）・夜 | 2 | `times`（例：`夕方\|夜`） |
| 場面 | 押した場所の種類（公園・自然、海・川沿い など） | 2 | `scenes`（例：`海・川沿い`） |
| ムード | 状況から決めたムード上位2つとの一致（1つにつき） | 1 | `moods`（例：`ノスタルジック\|しっとり`） |
| 評価 | いいね +1／合わない −1 | 1 | — |

例：8月の17時に江ノ島の海岸を押すと、「真夏の果実」（サザンオールスターズ）が
ゆかりの地5 ＋ 季節3 ＋ 時間帯2 ＋ 場面2 ＋ ムード1 ＝ 13点で1位になります（テスト `test_for_place.py` で確認）。
同じ場所でも1月なら季節の点が入らないので、1位は別の曲になります。

画面で別の日時を試すときは、URL の後ろに `?at=2026-08-15T17:00` のように付けて開きます。

### 曲・ゆかりの地を増やすとき

- `data/songs.csv` に1行足す。`seasons`・`times`・`scenes`・`places` は分かる分だけでよい（空欄可）
- 新しいゆかりの地は `data/landmarks.csv` に名前・緯度・経度・範囲（km）を足す
- 足したら `pytest music` を実行する。書き間違い（landmarks.csv に無い地名、決まっていない時間帯など）はテストで見つかる

## 対応している音楽アプリ

| アプリ | 曲へ直接リンクする条件 | 画面の中での再生 |
| --- | --- | --- |
| YouTube Music | `songs.csv` に `youtube_id` がある | YouTube の埋め込み（同じ動画） |
| Apple Music | `song_links.csv` の `apple_music` がある（`fill_links.py` で自動入力できる） | 30秒の試聴（`apple_preview`） |
| Spotify | `song_links.csv` の `spotify` に曲の URL を手で貼る | Spotify の埋め込み |

- 曲のページが分かっていれば、その曲へ直接リンクします（`direct: True`）
- 分かっていなければ「曲名 アーティスト名」で検索した結果のページへリンクします（`direct: False`）。なので、どのアプリでも必ずリンクが出ます
- アプリを増やすときは `links.py` の `SERVICES` に1行足します

## ファイル

| ファイル | 役割 | 元 |
| --- | --- | --- |
| `for_place.py` | つなぎ役。画面から呼ぶ入口 | 新規 |
| `place_kind.py` | 地図の分類（park など）→ 場所の種類（公園・自然 など） | 新規 |
| `landmarks.py`、`data/landmarks.csv` | ゆかりの地の場所と、押した場所からの距離 | 新規 |
| `links.py` | 音楽アプリへのリンクと再生用の情報 | 新規 |
| `fill_links.py` | Apple Music の曲ページを自動で探して `song_links.csv` を埋める道具 | 新規 |
| `recommender.py` | 状況から曲に点数を付けて選び、理由を付ける | soundspot から（ゆかりの地・季節・時間帯・場面を追加） |
| `context.py`、`weather.py`、`places.py` | 時間帯・天気・場所の種類の一覧 | soundspot から |
| `data/songs.csv` | 曲の一覧（今は例の13曲） | soundspot から（列を追加） |
| `data/rules.json` | 状況ごとのムードの点数 | soundspot から |
| `data/song_links.csv` | 各アプリの曲ページの URL（空欄でよい） | 新規 |

## 曲のリンクを埋める

`data/songs.csv` に本物の曲を入れたら、リポジトリのフォルダ（music_playlist）で次を実行します。

```bash
python -m music.fill_links
```

- キー不要の無料 API（iTunes 検索）で探し、アーティスト名が一致した曲だけを書きます
- 手で書いた URL は上書きしません
- Spotify はキー（開発者登録）が必要なため自動では埋めません。曲ページの URL（`https://open.spotify.com/track/...`）を `song_links.csv` に手で貼るか、検索リンクのままにします
- YouTube Music は `songs.csv` の `youtube_id` を使います

## テスト

リポジトリのフォルダ（music_playlist）で次を実行し、全部 passed になることを確認します。

```bash
pytest music
```
