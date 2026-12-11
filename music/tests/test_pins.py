# 担当：音楽×地図の接続
# このファイルの役割：ゆかりの地のピン（music/pins.py）のテスト。

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from music import landmarks, pins, recommender  # noqa: E402

LANDMARKS = {
    "湘南": {"lat": 35.315, "lon": 139.45, "radius_km": 12},
    "丸の内": {"lat": 35.6812, "lon": 139.764, "radius_km": 1.5},
    "京都": {"lat": 35.0116, "lon": 135.7681, "radius_km": 8},
}


def test_counts_songs_per_place_and_sorts_by_count():
    songs = [
        {"places": ["湘南", "丸の内"]},
        {"places": ["湘南"]},
        {"places": ["京都"]},
        {"places": []},
    ]
    result = pins.build_pins(songs, LANDMARKS)
    assert [(p["name"], p["count"]) for p in result] == [("湘南", 2), ("丸の内", 1), ("京都", 1)]  # 同じ1曲なら landmarks の順
    assert result[0]["lat"] == 35.315 and result[0]["lon"] == 139.45


def test_same_place_written_twice_counts_once():
    assert pins.build_pins([{"places": ["湘南", "湘南"]}], LANDMARKS)[0]["count"] == 1


def test_unknown_place_name_is_skipped():
    assert pins.build_pins([{"places": ["どこか"]}], LANDMARKS) == []


def test_real_data_every_pin_has_coordinates_and_songs():
    result = pins.build_pins(recommender.load_songs(), landmarks.load_landmarks())
    assert len(result) > 0
    for pin in result:
        assert pin["count"] >= 1
        assert -90 <= pin["lat"] <= 90 and -180 <= pin["lon"] <= 180
