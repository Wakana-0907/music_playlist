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

入力は「押した場所」と「時刻」の2つだけです。そこから状況を推定し、曲ごとに当てはまる項目の点数を足して、高い順に5曲を選びます。機械学習は使わず、点数の重みは `data/rules.json` の `weights` で変えられます。

### 1. 場所と時刻から状況を推定する

| 状況 | どう決めるか | ファイル |
| --- | --- | --- |
| 場所の種類 | 地図の分類（park など）→ 無ければ名前の終わり方（〇〇駅・〇〇神社・〇〇浜 など） | `place_kind.py` |
| 時間帯 | **その場所・その日の日の出・日の入り**から決める。朝＝日の出の30分前〜3時間後、夕方＝日の入りの2時間前（15時より前にはしない）〜30分後、その間が昼、残りが夜。8月の17時は夕方、12月の17時半は夜になる | `sun.py` |
| 季節・日付 | 日本時間の月日（6〜8月＝夏 など） | `recommender.py` |
| 天気 | 今の時刻なら Open-Meteo（無料・キー不要）で調べる。`?at=` で過去・未来を試すときや取得に失敗したときは「天気不明」にして、天気の点は入れない | `weather.py` |

### 2. 曲に点数を付ける

| 項目 | 当てはまる条件 | 点数 | 曲の側（songs.csv） |
| --- | --- | --- | --- |
| ゆかりの地 | 押した場所が範囲内なら満点。範囲の外は離れるほど減り、範囲の2倍で0 | 5 | `places`（例：`湘南\|茅ヶ崎`）。場所は `data/landmarks.csv` |
| 　具体的な地名 | 範囲5km以内の地名（鎌倉・江ノ島など）の範囲内なら追加 | +1 | |
| 季節・日付 | 日付が一致（例 `12/24`）＞ 月が一致（例 `7\|8`）＞ 季節名が一致（例 `夏`） | 5 / 3 / 2 | `seasons` |
| 　季節外れ | 季節の決まった曲が、どれにも当てはまらない | −4 | |
| 天気 | 今の天気が一致（雨・雪など特徴的な天気だけ書く） | 3 | `weathers` |
| 時間帯 | 一致 | 2 | `times`（朝・昼・夕方・夜） |
| 　時間帯外れ | 時間帯の決まった曲が合わない | −1 | |
| 場面 | 場所の種類が一致 | 2 | `scenes` |
| ムード | 状況から決めたムード上位2つとの一致（1つにつき） | 1 | `moods` |
| 評価 | いいね +1／合わない −1 | 1 | — |

### 3. 5曲に絞る

- 同じアーティストは2曲まで（サザンばかり、にならないように）
- 同点の曲の順番は、日付と場所で決まる（同じ日・同じ場所なら毎回同じ。日や場所が変わると入れ替わる）

### 例（テストで確認済み）

| 場所・時刻 | 1位 | 理由 |
| --- | --- | --- |
| 江ノ島の海岸・8月15日17時 | 真夏の果実（サザンオールスターズ） | 湘南ゆかり5＋8月3＋夕方2＋海2＋ムード1＝13点 |
| 同じ場所・12月24日21時 | クリスマス・イブ／恋人がサンタクロース | 12/24の曲5点。夏の曲は季節外れで−4 |
| 鶴岡八幡宮・4月13時 | 鎌倉物語 | 「湘南」より範囲の狭い「鎌倉」を優先 |
| 清水寺・10月16時 | 京都の恋・女ひとり | 京都ゆかり＋お寺＋秋 |
| 公園・6月の雨の夜 | Rain（秦基博） | 雨の日に合う＋6月＋夜 |

### 推薦の検証（別の季節・時刻・天気で試す）

地図で場所を押すと、曲の一覧の上に「検証：日時・天気を変えて試す」が出ます。

- **日時を指定する**をオンにして、季節（春 4/5・梅雨 6/20・夏 8/15・秋 10/10・クリスマス 12/24・冬 1/15）と時刻（朝 7:00・昼 13:00・夕方 17:00・夜 21:00）のボタンを押すか、日付・時刻を直接入れる
- **天気**：自動（今の日時なら実際の天気、指定した日時なら不明）・晴れ・曇り・雨・雪・不明 から選ぶ
- **点数の内訳と上位10曲を表示**をオンにすると、各曲の点数が「ゆかりの地（湘南） +5 ／ 8月 +3 ／ 夕方 +2 … ＝ 13点」の形で出る
- URL の後ろに `?at=2026-08-15T17:00` を付けて開くと、最初からその日時が入った状態になる
- プログラムから試すときは `recommend_for_place(place, now=datetime(2026, 8, 15, 17, 0), get_weather=lambda lat, lon: "雨", count=10)`

### 曲・ゆかりの地を増やすとき

- `data/songs.csv` に1行足す。`seasons`・`times`・`scenes`・`places`・`weathers` は分かる分だけでよい（空欄可）。今は Apple Music で実在を確認した52曲
- 新しいゆかりの地は `data/landmarks.csv` に名前・緯度・経度・範囲（km）を足す
- 足したら `python -m music.fill_links` で Apple Music のリンクを埋め、`pytest music` を実行する。書き間違い（landmarks.csv に無い地名、決まっていない時間帯・ムードなど）はテストで見つかる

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
| `sun.py` | 日の出・日の入りと時間帯 | 新規 |
| `links.py` | 音楽アプリへのリンクと再生用の情報 | 新規 |
| `fill_links.py` | Apple Music の曲ページを自動で探して `song_links.csv` を埋める道具 | 新規 |
| `recommender.py` | 状況から曲に点数を付けて選び、理由を付ける | soundspot から（ゆかりの地・季節・時間帯・場面を追加） |
| `weather.py` | 天気（Open-Meteo） | soundspot から（API 接続を実装） |
| `context.py`、`places.py` | 時間帯（旧方式）・場所の種類の一覧 | soundspot から |
| `data/songs.csv` | 曲の一覧（実在の52曲） | soundspot から（列を追加） |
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
