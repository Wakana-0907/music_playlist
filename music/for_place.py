# 担当：音楽×地図の接続
# このファイルの役割：地図で押した場所から、おすすめの曲を選ぶ「つなぎ役」。
#   画面（Streamlit でも Flask でも）からは recommend_for_place() を1回呼ぶだけでよい。
#
#   流れ：
#     1. 地図の分類（kind / subclass / layer）→ 場所の種類（place_kind.py）
#     2. 天気（weather.py。失敗したらダミー値）と、時間帯・月・季節（日本時間）をそろえる
#     3. これまでの評価があれば受け取り、推薦（recommender.py）を呼ぶ
#     4. 各曲に、いろいろな音楽アプリへのリンクと再生用の情報（links.py）を付ける
#
#   使い方（檜野/app.py の例）：
#     from music.for_place import recommend_for_place
#     result = recommend_for_place(picked)   # picked は地図から返ってきた辞書
#     for song in result["songs"]: ...

from datetime import datetime
from zoneinfo import ZoneInfo

from music import recommender, weather
from music.context import get_time_of_day
from music.links import build_links, build_players, load_song_links
from music.place_kind import to_place_type

JAPAN = ZoneInfo("Asia/Tokyo")


class PlaceError(ValueError):
    """地図から受け取った場所の情報がおかしいときに出すエラー。"""
    pass


def read_place(place):
    """
    何をする関数か：地図から受け取った場所の辞書を確認し、使う値だけを取り出す。
    引数：place … {"name", "lat", "lon"（または "lng"）, "kind", "subclass", "layer"} を持つ辞書
    戻り値：{"name", "lat", "lon", "kind", "subclass", "layer"} の辞書
    """
    if not isinstance(place, dict):
        raise PlaceError("場所は辞書で渡してください")
    try:
        lat = float(place["lat"])
        lon = float(place["lon"] if "lon" in place else place["lng"])
    except (KeyError, TypeError, ValueError):
        raise PlaceError("lat（緯度）と lon（経度）を数値で指定してください")
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise PlaceError("緯度・経度の範囲が正しくありません")

    return {
        "name": str(place.get("name") or "").strip() or "この場所",
        "lat": lat,
        "lon": lon,
        "kind": str(place.get("kind") or ""),
        "subclass": str(place.get("subclass") or ""),
        "layer": str(place.get("layer") or ""),
    }


def build_situation(place, now=None, get_weather=weather.get_weather, rules=None):
    """
    何をする関数か：推薦に使う「状況」（場所の種類・天気・時間帯・月・季節・場所）を作る。
    引数：
        place       … read_place() の戻り値
        now         … 判定に使う日時（省略すると今の日本時間。テストで固定したいときに指定する）
        get_weather … 天気を調べる関数（テストで差し替える）
        rules       … recommender.load_rules() の戻り値（月 → 季節 の対応に使う）
    戻り値：{"place_type", "weather", "time_of_day", "month", "season", "place_name", "lat", "lon"} の辞書
    """
    if now is None:
        now = datetime.now(JAPAN)

    try:
        weather_label = get_weather(place["lat"], place["lon"])
    except Exception as e:
        print("天気の取得に失敗したため、ダミー値を使います：", e)
        weather_label = weather.DEFAULT_WEATHER

    return {
        "place_type": to_place_type(place["kind"], place["subclass"], place["layer"]),
        "weather": weather_label,
        "time_of_day": get_time_of_day(now.hour),
        "month": now.month,
        "season": recommender.season_of(now.month, rules),
        "place_name": place["name"],
        "lat": place["lat"],
        "lon": place["lon"],
    }


def recommend_for_place(place, feedback_scores=None, now=None, get_weather=weather.get_weather, song_links=None):
    """
    何をする関数か：地図で押した場所に合う曲を選ぶ。画面から呼ぶ入口。
    引数：
        place           … 地図から返ってきた場所の辞書（read_place() を参照）
        feedback_scores … {曲のID: 評価点}（いいね・合わない。無ければ省略）
        now, get_weather, song_links … テスト用。普段は省略する
    戻り値：
        {
          "place":   {"name", "lat", "lon"},
          "context": {"place_type", "weather", "time_of_day", "month", "season", "place_name", "lat", "lon"},
          "moods":   [{"tag", "score"}, ...],
          "songs":   [{"id", "title", "artist", "moods", "score", "reason",
                       "links": [{"service", "label", "url", "direct"}, ...],
                       "players": {"youtube_embed", "spotify_embed", "apple_preview"}}, ...]
        }
    """
    checked = read_place(place)
    rules = recommender.load_rules()
    situation = build_situation(checked, now=now, get_weather=get_weather, rules=rules)
    result = recommender.recommend(situation, feedback_scores or {}, rules=rules)

    if song_links is None:
        song_links = load_song_links()

    songs = []
    for song in result["songs"]:
        item = dict(song)
        item["links"] = build_links(song, song_links)
        item["players"] = build_players(song, song_links)
        songs.append(item)

    return {
        "place": {"name": checked["name"], "lat": checked["lat"], "lon": checked["lon"]},
        "context": situation,
        "moods": result["moods"],
        "songs": songs,
    }
