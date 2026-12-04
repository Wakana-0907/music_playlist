# 担当：C2
# このファイルの役割：場所の種類・天気・時間帯をまとめた「状況（context）」を作る。
#   app.py はこのファイルの build_context() を呼ぶだけでよい。
#   外部API（天気・周辺施設）が失敗しても、ダミー値に切り替えて推薦を続けられるようにしている。

from datetime import datetime

from music import places
from music import weather


def get_time_of_day(hour):
    """
    何をする関数か：時刻（0〜23時）から時間帯を判定する。
    引数：hour … 時（整数。例：17）
    戻り値："朝"（5〜10時）/ "昼"（10〜16時）/ "夕方"（16〜19時）/ "夜"（19〜5時）
    """
    if 5 <= hour < 10:
        return "朝"
    if 10 <= hour < 16:
        return "昼"
    if 16 <= hour < 19:
        return "夕方"
    return "夜"


def get_place_name(lat, lng):
    """
    何をする関数か：画面に表示する場所の名前を作る。
    引数：lat … 緯度、lng … 経度
    戻り値：場所の名前（例："清澄庭園付近"）
    """
    # TODO(C2): 近くの施設名を使って「◯◯付近」と返す。ヒント：places.py で Overpass API の結果の tags["name"] を取り出し、この関数に渡す
    return "現在地付近"


def build_context(lat, lng, now=None):
    """
    何をする関数か：場所の種類・天気・時間帯・場所の名前をまとめた辞書を作る。
    引数：
        lat, lng … 緯度・経度
        now … 判定に使う日時（省略すると今の時刻。テストで時刻を固定したいときに指定する）
    戻り値：{"place_type": ..., "weather": ..., "time_of_day": ..., "place_name": ...} の辞書
    """
    if now is None:
        # TODO(C2): サーバーの時計ではなく日本時間で判定する。ヒント：from zoneinfo import ZoneInfo、datetime.now(ZoneInfo("Asia/Tokyo"))
        now = datetime.now()

    # 外部APIが失敗しても止まらないように、try で囲んでダミー値に切り替える
    try:
        place_type = places.get_place_type(lat, lng)
    except Exception as e:
        print("周辺施設の取得に失敗したため、ダミー値を使います：", e)
        place_type = places.DEFAULT_PLACE_TYPE

    try:
        weather_label = weather.get_weather(lat, lng)
    except Exception as e:
        print("天気の取得に失敗したため、ダミー値を使います：", e)
        weather_label = weather.DEFAULT_WEATHER

    try:
        place_name = get_place_name(lat, lng)
    except Exception as e:
        print("場所の名前の取得に失敗しました：", e)
        place_name = "現在地付近"

    return {
        "place_type": place_type,
        "weather": weather_label,
        "time_of_day": get_time_of_day(now.hour),
        "place_name": place_name,
    }
