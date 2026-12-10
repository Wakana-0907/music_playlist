# 担当：音楽×地図の接続
# このファイルの役割：日の出・日の入りと時間帯の計算（music/sun.py）のテスト。

import os
import sys
from datetime import date, datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from music import sun  # noqa: E402

TOKYO = (35.6812, 139.7671)


def minutes(t):
    return t.hour * 60 + t.minute


def test_tokyo_sunrise_and_sunset_are_close_to_real_values():
    """国立天文台の値（東京）と5分以内で一致する"""
    sunrise, sunset = sun.sun_times(*TOKYO, date(2026, 6, 21))
    assert abs(minutes(sunrise) - (4 * 60 + 25)) <= 5   # 4:25
    assert abs(minutes(sunset) - (19 * 60 + 0)) <= 5    # 19:00
    sunrise, sunset = sun.sun_times(*TOKYO, date(2026, 12, 21))
    assert abs(minutes(sunrise) - (6 * 60 + 47)) <= 5   # 6:47
    assert abs(minutes(sunset) - (16 * 60 + 32)) <= 5   # 16:32


def test_okinawa_sun_sets_later_than_tokyo():
    _, tokyo = sun.sun_times(*TOKYO, date(2026, 8, 15))
    _, naha = sun.sun_times(26.2124, 127.6809, date(2026, 8, 15))
    assert minutes(naha) - minutes(tokyo) > 30


def test_time_of_day_labels():
    assert sun.time_of_day(*TOKYO, datetime(2026, 8, 15, 6, 0))[0] == "朝"
    assert sun.time_of_day(*TOKYO, datetime(2026, 8, 15, 13, 0))[0] == "昼"
    assert sun.time_of_day(*TOKYO, datetime(2026, 8, 15, 17, 0))[0] == "夕方"
    assert sun.time_of_day(*TOKYO, datetime(2026, 8, 15, 22, 0))[0] == "夜"
    assert sun.time_of_day(*TOKYO, datetime(2026, 12, 15, 17, 30))[0] == "夜"
    assert sun.time_of_day(*TOKYO, datetime(2026, 12, 15, 14, 0))[0] == "昼"   # 冬でも15時前は夕方にしない


def test_polar_night_falls_back_to_clock():
    label, sunrise, sunset = sun.time_of_day(78.0, 15.0, datetime(2026, 12, 21, 13, 0))
    assert (label, sunrise, sunset) == ("昼", None, None)
