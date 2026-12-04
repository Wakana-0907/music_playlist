# 担当：D1
# このファイルの役割：状況（context）からムードタグを計算し、合う曲を選んで理由を付ける。
#   推薦の流れ：
#     1. 状況（場所の種類・天気・時間帯）ごとに、data/rules.json の点数をムードタグへ加算する
#     2. 合計点の高いムードタグを上位2つ採用する
#     3. 曲ごとに「採用したタグと一致した数」＋「評価点（いいね +1／合わない -1）」で点数を付ける
#     4. 点数の高い順に最大5曲を返す。各曲に「なぜ選ばれたか」の説明文（reason）を付ける
#   機械学習は使わない。点数の調整は rules.json を書き換えるだけで行える。

import csv
import json
import os

# music フォルダ（このファイルがあるフォルダ）。data/ はこの中にある
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RULES_PATH = os.path.join(BASE_DIR, "data", "rules.json")
SONGS_PATH = os.path.join(BASE_DIR, "data", "songs.csv")

# 調整用の設定値
MAX_SONGS = 5          # 返す曲の最大数
TOP_MOOD_COUNT = 2     # 採用するムードタグの数
FEEDBACK_WEIGHT = 1    # 評価点1あたりの加点（いいね1回で +1、合わない1回で -1）

# 状況のうち、rules.json で点数を見る項目
CONTEXT_KEYS = ["place_type", "weather", "time_of_day"]


def load_rules(path=RULES_PATH):
    """
    何をする関数か：rules.json（状況 → ムードタグの加点ルール）を読み込む。
    引数：path … ファイルの場所（省略すると data/rules.json）
    戻り値：ルールの辞書
    """
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def load_songs(path=SONGS_PATH):
    """
    何をする関数か：songs.csv（曲データ）を読み込む。「#」で始まる行はコメントとして読み飛ばす。
    引数：path … ファイルの場所（省略すると data/songs.csv）
    戻り値：曲のリスト。1曲は {"id", "title", "artist", "youtube_id", "moods"} の辞書で、
            moods はタグのリスト（例：["開放的", "穏やか"]）
    """
    lines = []
    # utf-8-sig にしておくと、Excel で保存した CSV（先頭に BOM が付く）も読める
    with open(path, encoding="utf-8-sig", newline="") as f:
        for line in f:
            if line.strip() == "" or line.startswith("#"):
                continue
            lines.append(line)

    songs = []
    reader = csv.DictReader(lines)
    for row in reader:
        moods = []
        for tag in (row.get("moods") or "").split("|"):
            tag = tag.strip()
            if tag != "":
                moods.append(tag)

        songs.append({
            "id": (row.get("id") or "").strip(),
            "title": (row.get("title") or "").strip(),
            "artist": (row.get("artist") or "").strip(),
            "youtube_id": (row.get("youtube_id") or "").strip(),
            "moods": moods,
        })
    return songs


def calc_mood_scores(context, rules):
    """
    何をする関数か：状況に合わせて、ムードタグごとの合計点を計算する。
    引数：
        context … {"place_type": "公園・自然", "weather": "晴れ", "time_of_day": "夕方", ...}
        rules   … load_rules() で読み込んだ辞書
    戻り値：{ムードタグ: 合計点} の辞書（例：{"穏やか": 2, "開放的": 2, "ノスタルジック": 2}）
    """
    scores = {}
    for key in CONTEXT_KEYS:
        value = context.get(key)                 # 例："公園・自然"
        rules_for_key = rules.get(key, {})       # 例：rules["place_type"]
        points = rules_for_key.get(value, {})    # 例：{"穏やか": 2, "開放的": 1}
        for tag in points:
            scores[tag] = scores.get(tag, 0) + points[tag]
    return scores


def get_score(item):
    """
    何をする関数か：並べ替え（sort）のときに使う「点数」を取り出す。
    引数：item … "score" を持つ辞書
    戻り値：点数
    """
    return item["score"]


def pick_top_moods(mood_scores, count=TOP_MOOD_COUNT):
    """
    何をする関数か：合計点の高いムードタグを上位から count 個選ぶ。0点以下のタグは選ばない。
    引数：mood_scores … calc_mood_scores() の戻り値、count … 選ぶ数
    戻り値：[{"tag": "開放的", "score": 3}, ...] のリスト
    """
    items = []
    for tag in mood_scores:
        if mood_scores[tag] > 0:
            items.append({"tag": tag, "score": mood_scores[tag]})

    # 点数の高い順に並べる。同点のときは rules.json に先に出てきたタグが前になる
    # TODO(D1): 同点のときの決め方を検討する。ヒント：場所のタグを優先する、ランダムにする、など
    items.sort(key=get_score, reverse=True)
    return items[:count]


def make_reason(matched_tags, feedback_score):
    """
    何をする関数か：曲が選ばれた理由の説明文を作る。
    引数：matched_tags … 一致したムードタグのリスト、feedback_score … その曲の評価点
    戻り値：説明文（例：「開放的」「穏やか」が一致しました）
    """
    if len(matched_tags) > 0:
        reason = ""
        for tag in matched_tags:
            reason = reason + "「" + tag + "」"
        reason = reason + "が一致しました"
    else:
        reason = "一致するムードはありませんが、候補として選びました"

    if feedback_score > 0:
        reason = reason + "（いいね評価で加点）"
    elif feedback_score < 0:
        reason = reason + "（「合わない」評価で減点）"
    # TODO(D1): 状況（例：夕方・公園）も含めた、より分かりやすい説明文にする。ヒント：引数に context を追加する
    return reason


def score_song(song, top_tags, feedback_scores):
    """
    何をする関数か：1曲の点数を計算する。
    引数：
        song            … 曲の辞書（load_songs() の1件）
        top_tags        … 採用したムードタグのリスト（例：["開放的", "ノスタルジック"]）
        feedback_scores … {曲のID: 評価点} の辞書
    戻り値：(点数, 一致したタグのリスト, 評価点) の3つ
    """
    matched_tags = []
    for tag in song["moods"]:
        if tag in top_tags:
            matched_tags.append(tag)

    feedback_score = feedback_scores.get(song["id"], 0)
    score = len(matched_tags) + feedback_score * FEEDBACK_WEIGHT
    return score, matched_tags, feedback_score


def recommend(context, feedback_scores=None, rules=None, songs=None):
    """
    何をする関数か：状況から、おすすめの曲を最大 MAX_SONGS 曲選ぶ。app.py から呼ばれる入口。
    引数：
        context         … 状況の辞書（music/context.py の build_context() や music/for_place.py が作る）
        feedback_scores … {曲のID: 評価点} の辞書（省略すると評価なし）
        rules, songs    … テスト用。省略すると data フォルダのファイルを読み込む
    戻り値：{"moods": [...], "songs": [...]} の辞書（形式は docs/API.md）
    """
    if feedback_scores is None:
        feedback_scores = {}
    if rules is None:
        rules = load_rules()
    if songs is None:
        songs = load_songs()

    mood_scores = calc_mood_scores(context, rules)
    moods = pick_top_moods(mood_scores, TOP_MOOD_COUNT)

    top_tags = []
    for mood in moods:
        top_tags.append(mood["tag"])

    candidates = []
    for song in songs:
        score, matched_tags, feedback_score = score_song(song, top_tags, feedback_scores)
        candidates.append({
            "id": song["id"],
            "title": song["title"],
            "artist": song["artist"],
            "youtube_id": song["youtube_id"],
            "moods": song["moods"],
            "score": score,
            "reason": make_reason(matched_tags, feedback_score),
        })

    # 点数の高い順に並べる。同点のときは songs.csv の上にある曲が前になる
    # TODO(D1): 毎回同じ曲ばかりにならないよう、同点の曲の順番を入れ替える工夫を入れる。ヒント：random.shuffle() してから sort する
    candidates.sort(key=get_score, reverse=True)
    return {"moods": moods, "songs": candidates[:MAX_SONGS]}
