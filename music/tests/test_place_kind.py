# 担当：音楽×地図の接続
# このファイルの役割：地図の分類 → 場所の種類 の変換（music/place_kind.py）のテスト。
#   実行方法：リポジトリのフォルダ（music_playlist）で `pytest music` と入力する。

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from music.place_kind import to_place_type  # noqa: E402


def test_park_is_park_and_nature():
    assert to_place_type(kind="park", subclass="park") == "公園・自然"


def test_subclass_is_checked_before_kind():
    # 細かい分類（shrine）があれば、大きな分類より優先する
    assert to_place_type(kind="attraction", subclass="shrine") == "神社・寺・史跡"


def test_water_layer_without_kind_is_waterside():
    assert to_place_type(kind="", subclass="", layer="water_name_point_label") == "海・川沿い"


def test_station():
    assert to_place_type(kind="railway", subclass="station", layer="poi_transit") == "駅・繁華街"


def test_unknown_is_other():
    assert to_place_type(kind="atm") == "その他"
    assert to_place_type() == "その他"


def test_upper_case_and_none_are_ok():
    assert to_place_type(kind="PARK", subclass=None) == "公園・自然"


def test_island_and_cape_are_waterside():
    assert to_place_type(kind="island") == "海・川沿い"
    assert to_place_type(kind="cape") == "海・川沿い"
