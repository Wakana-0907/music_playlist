# 担当：音楽×地図の接続
# このファイルの役割：地図の場所 → おすすめ曲 のつなぎ役（music/for_place.py）のテスト。
#   本物の rules.json・songs.csv を使い、時刻と天気は固定する。

import os
import sys
from datetime import datetime

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from music import links  # noqa: E402
from music.for_place import PlaceError, recommend_for_place  # noqa: E402

# 檜野/map_ui の地図で「牡丹町公園」を押したときに返ってくる形
PARK = {"id": 1, "name": "牡丹町公園", "lat": 35.6705, "lon": 139.7960, "kind": "park", "subclass": "park", "layer": "musiz-place-label"}
EVENING = datetime(2026, 12, 4, 16, 0)  # 12月の東京は 16:27 ごろ日の入り → 16時は夕方


def sunny(lat, lon):
    return "晴れ"


def test_park_in_the_evening():
    result = recommend_for_place(PARK, now=EVENING, get_weather=sunny, song_links={})
    assert result["place"] == {"name": "牡丹町公園", "lat": 35.6705, "lon": 139.7960}
    assert result["context"] == {
        "place_type": "公園・自然", "weather": "晴れ", "time_of_day": "夕方", "sunrise": "06:34", "sunset": "16:27",
        "month": 12, "day": 4, "date": "2026-12-04", "season": "冬",
        "place_name": "牡丹町公園", "lat": 35.6705, "lon": 139.7960,
    }
    assert len(result["moods"]) > 0
    assert 1 <= len(result["songs"]) <= 5


def test_every_song_has_links_for_every_service_and_players():
    result = recommend_for_place(PARK, now=EVENING, get_weather=sunny, song_links={})
    for song in result["songs"]:
        assert [item["service"] for item in song["links"]] == [s["key"] for s in links.SERVICES]
        assert set(song["players"]) == {"youtube_embed", "spotify_embed", "apple_preview"}
        assert song["reason"] != ""


def test_weather_failure_means_unknown():
    def broken(lat, lon):
        raise OSError("network down")
    result = recommend_for_place(PARK, now=EVENING, get_weather=broken, song_links={})
    assert result["context"]["weather"] is None
    assert len(result["songs"]) > 0


def test_lng_key_is_also_accepted_and_name_can_be_missing():
    result = recommend_for_place({"lat": 35.0, "lng": 139.0}, now=EVENING, get_weather=sunny, song_links={})
    assert result["place"]["name"] == "この場所"
    assert result["context"]["place_type"] == "その他"


def test_feedback_changes_the_first_song():
    plain = recommend_for_place(PARK, now=EVENING, get_weather=sunny, song_links={})
    last = plain["songs"][-1]["id"]
    liked = recommend_for_place(PARK, feedback_scores={last: 10}, now=EVENING, get_weather=sunny, song_links={})
    assert liked["songs"][0]["id"] == last


@pytest.mark.parametrize("bad", [None, {}, {"lat": "x", "lon": 1}, {"lat": 100, "lon": 0}])
def test_bad_place_raises(bad):
    with pytest.raises(PlaceError):
        recommend_for_place(bad, now=EVENING, get_weather=sunny, song_links={})


# 江ノ島の西側の海岸（片瀬西浜）。地図では kind="beach" で返ってくる
ENOSHIMA_BEACH = {"name": "片瀬西浜海水浴場", "lat": 35.3075, "lon": 139.4795, "kind": "beach", "subclass": "beach", "layer": "musiz-place-label"}


def test_enoshima_beach_in_august_at_five_pm_picks_manatsu_no_kajitsu():
    """7・8月の夏、江ノ島の海岸で17時 → サザンの「真夏の果実」が1位になる"""
    result = recommend_for_place(ENOSHIMA_BEACH, now=datetime(2026, 8, 15, 17, 0), get_weather=sunny, song_links={})
    top = result["songs"][0]
    assert result["context"]["place_type"] == "海・川沿い"
    assert result["context"]["season"] == "夏"
    assert (top["title"], top["artist"]) == ("真夏の果実", "サザンオールスターズ")
    assert top["reason"].startswith("湘南ゆかりの曲・8月の曲・夕方に合う・海・川沿いに合う")


def test_same_beach_in_winter_does_not_pick_manatsu_no_kajitsu_first():
    """同じ場所でも1月の昼なら、7・8月の曲は1位にならない"""
    result = recommend_for_place(ENOSHIMA_BEACH, now=datetime(2026, 1, 10, 12, 0), get_weather=sunny, song_links={})
    assert result["songs"][0]["title"] != "真夏の果実"


def test_far_away_place_gets_no_shonan_points():
    """丸の内の夜は、湘南ゆかりの曲ではなく丸の内ゆかりの曲が1位"""
    marunouchi = {"name": "東京駅", "lat": 35.6812, "lon": 139.7671, "kind": "railway", "subclass": "station"}
    result = recommend_for_place(marunouchi, now=datetime(2026, 8, 15, 21, 0), get_weather=sunny, song_links={})
    assert result["songs"][0]["title"] == "丸ノ内サディスティック"
    assert all("湘南" not in song["reason"] for song in result["songs"])


def rainy(lat, lon):
    return "雨"


def test_past_or_future_time_does_not_use_live_weather():
    """?at= で過去・未来の日時を試すときは、今の天気を使わない（ネットにもつながない）"""
    result = recommend_for_place(PARK, now=datetime(2020, 8, 15, 17, 0), song_links={})
    assert result["context"]["weather"] is None


def test_time_of_day_follows_the_sun():
    """同じ17時でも、8月の江ノ島は夕方、12月はもう夜"""
    august = recommend_for_place(ENOSHIMA_BEACH, now=datetime(2026, 8, 15, 17, 0), get_weather=sunny, song_links={})
    december = recommend_for_place(ENOSHIMA_BEACH, now=datetime(2026, 12, 15, 17, 30), get_weather=sunny, song_links={})
    assert august["context"]["time_of_day"] == "夕方"
    assert december["context"]["time_of_day"] == "夜"


def test_christmas_eve_night_picks_a_christmas_song_even_at_enoshima():
    """12/24の夜は、江ノ島でも夏の曲ではなくクリスマスの曲が1位（季節外れの曲は減点）"""
    result = recommend_for_place(ENOSHIMA_BEACH, now=datetime(2026, 12, 24, 21, 0), get_weather=sunny, song_links={})
    assert result["songs"][0]["title"] in ("クリスマス・イブ", "恋人がサンタクロース")
    assert all(song["title"] != "真夏の果実" for song in result["songs"][:3])


def test_kyoto_temple_in_autumn_picks_kyoto_songs():
    kiyomizu = {"name": "清水寺", "lat": 34.9949, "lon": 135.7850, "kind": "place_of_worship"}
    result = recommend_for_place(kiyomizu, now=datetime(2026, 10, 10, 16, 0), get_weather=sunny, song_links={})
    top_two = {song["title"] for song in result["songs"][:2]}
    assert top_two == {"京都の恋", "女ひとり"}


def test_specific_place_beats_wide_area():
    """鎌倉では、「湘南」全体の曲より「鎌倉」の曲が上（範囲の狭い地名を優先）"""
    hachimangu = {"name": "鶴岡八幡宮", "lat": 35.3259, "lon": 139.5564, "kind": "place_of_worship"}
    result = recommend_for_place(hachimangu, now=datetime(2026, 4, 5, 13, 0), get_weather=sunny, song_links={})
    assert result["songs"][0]["title"] == "鎌倉物語"


def test_rain_boosts_rain_songs():
    park_night = datetime(2026, 6, 20, 22, 0)
    dry = recommend_for_place(PARK, now=park_night, get_weather=sunny, song_links={})
    wet = recommend_for_place(PARK, now=park_night, get_weather=rainy, song_links={})
    assert wet["songs"][0]["title"] == "Rain"
    assert dry["songs"][0]["title"] != "Rain"


def test_same_artist_at_most_twice():
    """湘南の夏はサザンの曲が多いが、5曲の中には2曲まで"""
    result = recommend_for_place(ENOSHIMA_BEACH, now=datetime(2026, 8, 15, 17, 0), get_weather=sunny, song_links={})
    artists = [song["artist"] for song in result["songs"]]
    assert max(artists.count(artist) for artist in artists) <= 2


def test_name_is_used_when_map_category_is_unknown():
    station = {"name": "品川駅", "lat": 35.6285, "lon": 139.7388}
    result = recommend_for_place(station, now=EVENING, get_weather=sunny, song_links={})
    assert result["context"]["place_type"] == "駅・繁華街"


def test_count_can_be_increased_for_checking():
    result = recommend_for_place(PARK, now=EVENING, get_weather=sunny, song_links={}, count=10)
    assert len(result["songs"]) == 10
    for song in result["songs"]:
        assert sum(value for _, value in song["points"]) == song["score"]
