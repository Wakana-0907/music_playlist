# 担当：音楽×地図の接続
# このファイルの役割：ゆかりの地の距離計算（music/landmarks.py）と、季節・時間帯などの加点（music/recommender.py）のテスト。

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from music import landmarks, recommender  # noqa: E402

LANDMARKS = {"湘南": {"lat": 35.315, "lon": 139.45, "radius_km": 12}, "丸の内": {"lat": 35.6812, "lon": 139.764, "radius_km": 1.5}}


def test_distance_tokyo_to_enoshima_is_about_50km():
    d = landmarks.distance_km(35.6812, 139.7671, 35.2995, 139.4805)
    assert 45 < d < 55


def test_closeness_inside_edge_and_outside():
    shonan = LANDMARKS["湘南"]
    assert landmarks.closeness(35.2995, 139.4805, shonan) == 1.0     # 江ノ島（約3km）
    assert 0.6 < landmarks.closeness(35.45, 139.45, shonan) < 0.9    # 北に約15km（範囲の外なので少し減る）
    assert landmarks.closeness(35.6812, 139.7671, shonan) == 0.0     # 東京駅


def test_best_place_ignores_unknown_names():
    assert landmarks.best_place(35.2995, 139.4805, ["どこか", "湘南"], LANDMARKS) == ("湘南", 1.0)
    assert landmarks.best_place(35.2995, 139.4805, ["丸の内"], LANDMARKS) == (None, 0.0)


def test_real_landmarks_file_has_every_place_used_in_songs():
    """songs.csv の places に書いた名前は、すべて landmarks.csv にある（書き間違いの検出用）"""
    known = landmarks.load_landmarks()
    for song in recommender.load_songs():
        for name in song["places"]:
            assert name in known, song["title"] + " のゆかりの地「" + name + "」が landmarks.csv にありません"


def test_real_songs_use_known_scenes_times_and_seasons():
    """songs.csv の scenes・times・seasons に書いた値が、決まった名前か月の数字になっている"""
    from music.places import PLACE_TYPES
    for song in recommender.load_songs():
        assert set(song["scenes"]) <= set(PLACE_TYPES), song["title"]
        assert set(song["times"]) <= {"朝", "昼", "夕方", "夜"}, song["title"]
        for value in song["seasons"]:
            ok_date = "/" in value and all(part.isdigit() for part in value.split("/"))
            assert value in {"春", "夏", "秋", "冬"} or value in [str(m) for m in range(1, 13)] or ok_date, song["title"]
        assert set(song["weathers"]) <= {"晴れ", "雨", "雪", "曇り"}, song["title"]
        assert set(song["moods"]) <= {"穏やか", "開放的", "アップテンポ", "しっとり", "ノスタルジック", "和風"}, song["title"]


SONG = {"id": "x", "title": "曲", "artist": "A", "youtube_id": "", "moods": ["開放的"],
        "seasons": ["7", "8"], "times": ["夕方"], "scenes": ["海・川沿い"], "places": ["湘南"]}


def test_each_feature_adds_its_weight():
    rules = {"weights": {"place": 5, "season": 3, "time": 2, "scene": 2, "mood": 1, "feedback": 1}}
    full = {"place_type": "海・川沿い", "time_of_day": "夕方", "month": 8, "lat": 35.2995, "lon": 139.4805}
    score, matched, _, _ = recommender.score_song(SONG, ["開放的"], {}, full, rules, LANDMARKS)
    assert (score, matched) == (13, ["開放的"])

    june = dict(full, month=6)  # 6月は「夏」だが、この曲は 7|8 だけ → 季節の3点が入らず、季節外れで −4
    assert recommender.score_song(SONG, ["開放的"], {}, june, rules, LANDMARKS)[0] == 6

    tokyo = dict(full, lat=35.6812, lon=139.7671)
    assert recommender.score_song(SONG, ["開放的"], {}, tokyo, rules, LANDMARKS)[0] == 8


def test_season_name_matches_by_month():
    song = dict(SONG, seasons=["夏"])
    features = recommender.match_features(song, {"month": 6}, {}, LANDMARKS)
    assert features["season"] == "夏"
    assert recommender.match_features(song, {"month": 12}, {}, LANDMARKS)["season"] is None


def test_weights_can_be_changed_in_rules():
    rules = {"weights": {"place": 100}}
    full = {"lat": 35.2995, "lon": 139.4805}
    assert recommender.score_song(dict(SONG, moods=[]), [], {}, full, rules, LANDMARKS)[0] == 100


def test_points_add_up_to_the_score():
    """画面に出す点数の内訳を足すと、点数と同じになる"""
    rules = {"weights": {"place": 5, "season": 3, "time": 2, "scene": 2, "mood": 1, "feedback": 1}}
    full = {"place_type": "海・川沿い", "time_of_day": "夕方", "month": 8, "lat": 35.2995, "lon": 139.4805}
    score, _, _, features = recommender.score_song(SONG, ["開放的"], {"x": 2}, full, rules, LANDMARKS)
    assert sum(value for _, value in features["points"]) == score == 15
    assert ("ゆかりの地（湘南）", 5.0) in features["points"]
    assert ("評価", 2) in features["points"]
