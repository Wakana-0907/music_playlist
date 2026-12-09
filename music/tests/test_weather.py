# 担当：音楽×地図の接続
# このファイルの役割：天気の取得（music/weather.py）のテスト。インターネットにはつながず、返事は偽物を使う。

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from music import weather  # noqa: E402


@pytest.mark.parametrize("code,label", [(0, "晴れ"), (1, "晴れ"), (3, "曇り"), (45, "曇り"), (61, "雨"), (81, "雨"), (95, "雨"), (73, "雪"), (86, "雪")])
def test_convert_weather_code(code, label):
    assert weather.convert_weather_code(code) == label


def test_get_weather_uses_cache():
    weather._cache.clear()
    calls = []

    def fake(url):
        calls.append(url)
        return {"current": {"weather_code": 61}}

    assert weather.get_weather(35.0, 139.0, fetch=fake, now=1000) == "雨"
    assert weather.get_weather(35.001, 139.001, fetch=fake, now=1100) == "雨"   # 近くて10分以内 → 聞き直さない
    assert len(calls) == 1
    weather.get_weather(35.0, 139.0, fetch=fake, now=2000)                       # 10分以上たった → 聞き直す
    assert len(calls) == 2
    weather._cache.clear()
