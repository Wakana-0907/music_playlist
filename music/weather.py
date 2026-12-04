# 担当：C2
# このファイルの役割：緯度・経度から現在の天気を調べ、"晴れ" / "雨" / "雪" / "曇り" のどれかで返す。
#   現在は外枠のため、常に "晴れ" を返すダミーになっている。
#   ここで返す文字列は data/rules.json の "weather" の名前と一致させること。

# 返してよい天気の一覧（rules.json の "weather" と同じ）
WEATHER_LABELS = ["晴れ", "雨", "雪", "曇り"]

# 外部APIに失敗したときなどに使う値
DEFAULT_WEATHER = "晴れ"


def get_weather(lat, lng):
    """
    何をする関数か：指定した場所の現在の天気を調べる。
    引数：lat … 緯度、lng … 経度
    戻り値："晴れ" / "雨" / "雪" / "曇り" のどれか（文字列）
    """
    # TODO(C2): Open-Meteo API を呼び出して本物の天気を取得する。ヒント：requests.get("https://api.open-meteo.com/v1/forecast", params={"latitude": lat, "longitude": lng, "current": "weather_code"}, timeout=5)
    # TODO(C2): 戻ってきた JSON の ["current"]["weather_code"] を convert_weather_code() で日本語に変換する。ヒント：失敗時は例外を出せば context.py がダミー値に切り替える
    return DEFAULT_WEATHER


def convert_weather_code(code):
    """
    何をする関数か：Open-Meteo の天気コード（WMO コード、数値）を日本語の天気に変換する。
    引数：code … 天気コード（例：0、61）
    戻り値："晴れ" / "雨" / "雪" / "曇り" のどれか
    """
    # TODO(C2): コードの対応表を完成させる。ヒント：0〜1=晴れ、2〜3・45・48=曇り、51〜67・80〜82・95〜99=雨、71〜77・85〜86=雪
    if code == 0 or code == 1:
        return "晴れ"
    return DEFAULT_WEATHER
