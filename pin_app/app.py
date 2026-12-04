from flask import Flask, abort, render_template, request

app = Flask(__name__)

# ---------------------------------------------------------------
# データ
# いまはサンプルです。あとでデータベースの値に置き換えるときは、
# get_place() の中身だけを書き換えれば、画面はそのまま動きます。
# ---------------------------------------------------------------
SAMPLE_PLACES = {
    "inokashira": {
        "name": "井の頭公園",
        "type": "公園",
        "now": {"weather": "雨", "time": "夕方"},
        "top": {
            "title": "雨上がりの散歩道",
            "artist": "サンプルアーティスト",
            "spotify": "track/4uLU6hMCjMI75M1A2tKUQC",
        },
        "playlists": [
            {"name": "雨の日の静かな午後", "count": 24, "spotify": "playlist/37i9dQZF1DXcBWIGoYBM5M"},
            {"name": "公園をぶらぶら", "count": 18, "spotify": "playlist/37i9dQZF1DXcBWIGoYBM5M"},
            {"name": "夕暮れの帰り道", "count": 21, "spotify": "playlist/37i9dQZF1DXcBWIGoYBM5M"},
        ],
        "visits": {
            "count": 7,
            "history": [
                {"date": "12/01", "time": "夕方", "weather": "雨", "title": "雨上がりの散歩道", "artist": "サンプルアーティスト"},
                {"date": "11/24", "time": "昼", "weather": "晴れ", "title": "ひなたのベンチ", "artist": "サンプルバンド"},
                {"date": "11/17", "time": "朝", "weather": "曇り", "title": "冬のはじまり", "artist": "サンプルアーティスト"},
            ],
        },
        "ranking": {
            "same": [
                {"title": "雨上がりの散歩道", "artist": "サンプルアーティスト", "count": 42},
                {"title": "傘のむこう", "artist": "サンプルバンド", "count": 31},
                {"title": "水たまりのワルツ", "artist": "サンプルトリオ", "count": 24},
                {"title": "夕立のあとで", "artist": "サンプルアーティスト", "count": 17},
                {"title": "しずかな窓辺", "artist": "サンプルバンド", "count": 11},
            ],
            "all": [
                {"title": "ひなたのベンチ", "artist": "サンプルバンド", "count": 96},
                {"title": "雨上がりの散歩道", "artist": "サンプルアーティスト", "count": 74},
                {"title": "春のしるし", "artist": "サンプルトリオ", "count": 58},
                {"title": "傘のむこう", "artist": "サンプルバンド", "count": 47},
                {"title": "夕焼けのバス停", "artist": "サンプルアーティスト", "count": 39},
            ],
        },
    },
}


def get_place(place_id):
    """場所のIDから、画面に出すデータを返す。見つからなければ None。
    データベースにつなぐときは、ここで検索して、上と同じ形の辞書を返す。"""
    return SAMPLE_PLACES.get(place_id)


# ---------------------------------------------------------------
# ルート
# ---------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html", places=SAMPLE_PLACES)


@app.route("/map")
def map_page():
    # マップ画面ができるまでの仮の置き場
    return "マップ画面はまだありません。", 200


@app.route("/pin/<place_id>")
def pin(place_id):
    place = get_place(place_id)
    if place is None:
        abort(404)

    # ランキングの切り替え。?range=same か ?range=all
    range_key = request.args.get("range", "same")
    if range_key not in ("same", "all"):
        range_key = "same"

    return render_template(
        "pin.html",
        place_id=place_id,
        place=place,
        range_key=range_key,
        ranking=place["ranking"][range_key],
    )


if __name__ == "__main__":
    app.run(debug=True)
