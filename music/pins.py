# 担当：音楽×地図の接続
# このファイルの役割：曲の「ゆかりの地」を、地図に立てるピンの一覧にする。
#   ゆかりの地の場所は data/landmarks.csv、どの曲がどこにゆかりがあるかは data/songs.csv の places 列。
#   地図の画面（檜野/app.py）が build_pins() を呼んで、戻り値をそのまま地図に渡す。


def build_pins(songs, landmarks):
    """
    何をする関数か：ゆかりの地ごとに、曲が何曲あるかを数えて、ピンの一覧を作る。
    引数：
        songs     … recommender.load_songs() の戻り値（曲のリスト）
        landmarks … landmarks.load_landmarks() の戻り値（{名前: {"lat", "lon", "radius_km"}}）
    戻り値：[{"name", "lat", "lon", "count"}] のリスト。曲が多い順（同じ数なら landmarks.csv に書いた順）。
            曲が1曲もない場所と、landmarks.csv に無い名前は含めない
    """
    counts = {}
    for song in songs:
        # 同じ曲に同じ地名が2回書かれていても、1曲として数える
        for name in set(song.get("places") or []):
            counts[name] = counts.get(name, 0) + 1

    pins = []
    for name, landmark in landmarks.items():
        count = counts.get(name, 0)
        if count == 0:
            continue
        pins.append({"name": name, "lat": landmark["lat"], "lon": landmark["lon"], "count": count})

    # sort は順番を保つので、同じ曲数のものは landmarks.csv の順のまま残る
    pins.sort(key=lambda pin: -pin["count"])
    return pins
