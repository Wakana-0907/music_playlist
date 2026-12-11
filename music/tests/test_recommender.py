# 担当：D1
# このファイルの役割：推薦ロジック（music/recommender.py）が正しく動くか確かめるテスト。
#   実行方法：リポジトリのフォルダ（music_playlist）で `pytest music` と入力する。
#   rules.json や songs.csv を書き換えたら、必ず実行して全部「passed」になるか確認する。
#   多くのテストは、このファイルの中で作ったテスト用のルール・曲を使うので、
#   D2 が songs.csv を差し替えても結果が変わらないようにしている。

import os
import sys

# tests フォルダの2つ上（リポジトリのフォルダ）を読み込み先に追加し、music を import できるようにする
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from music import recommender  # noqa: E402

# テスト用のルール（data/rules.json の初期値の一部と同じ）
TEST_RULES = {
    "place_type": {"公園・自然": {"穏やか": 2, "開放的": 1}, "駅・繁華街": {"アップテンポ": 2}},
    "weather": {"晴れ": {"開放的": 1, "アップテンポ": 1}, "雨": {"しっとり": 2}},
    "time_of_day": {"夕方": {"ノスタルジック": 2}, "昼": {}},
}

# テスト用の曲
# アーティストは全部別にしておく（同じアーティストは2曲までしか並ばないため）
TEST_SONGS = [
    {"id": "t1", "title": "曲1", "artist": "A1", "youtube_id": "", "moods": ["しっとり"]},
    {"id": "t2", "title": "曲2", "artist": "A2", "youtube_id": "", "moods": ["穏やか", "開放的"]},
    {"id": "t3", "title": "曲3", "artist": "A3", "youtube_id": "", "moods": ["開放的"]},
    {"id": "t4", "title": "曲4", "artist": "A4", "youtube_id": "", "moods": ["アップテンポ"]},
    {"id": "t5", "title": "曲5", "artist": "A5", "youtube_id": "", "moods": ["和風"]},
    {"id": "t6", "title": "曲6", "artist": "A6", "youtube_id": "", "moods": ["ノスタルジック"]},
]

PARK_SUNNY_NOON = {"place_type": "公園・自然", "weather": "晴れ", "time_of_day": "昼"}


def test_calc_mood_scores_adds_points():
    """公園・自然 ＋ 晴れ ＋ 昼 → 穏やか2、開放的2（1+1）、アップテンポ1 になる"""
    scores = recommender.calc_mood_scores(PARK_SUNNY_NOON, TEST_RULES)
    assert scores == {"穏やか": 2, "開放的": 2, "アップテンポ": 1}


def test_pick_top_moods_returns_top_two():
    """合計点の高い順に2つ選ばれ、0点のタグは選ばれない"""
    top = recommender.pick_top_moods({"穏やか": 1, "開放的": 3, "しっとり": 0, "和風": 2})
    assert top == [{"tag": "開放的", "score": 3}, {"tag": "和風", "score": 2}]


def test_recommend_puts_matching_songs_first():
    """採用タグ（穏やか・開放的）と2つ一致する曲が1位、1つ一致する曲が2位になる"""
    result = recommender.recommend(PARK_SUNNY_NOON, {}, TEST_RULES, TEST_SONGS)
    assert [m["tag"] for m in result["moods"]] == ["穏やか", "開放的"]
    assert result["songs"][0]["id"] == "t2"
    assert result["songs"][0]["score"] == 2
    assert result["songs"][1]["id"] == "t3"
    assert "「開放的」が一致しました" in result["songs"][1]["reason"]


def test_recommend_returns_at_most_five_songs():
    """曲が6曲あっても、返すのは最大5曲"""
    result = recommender.recommend(PARK_SUNNY_NOON, {}, TEST_RULES, TEST_SONGS)
    assert len(result["songs"]) == recommender.MAX_SONGS


def test_feedback_changes_ranking():
    """いいねされた曲は上がり、「合わない」とされた曲は下がる"""
    feedback_scores = {"t4": 3, "t2": -2}
    result = recommender.recommend(PARK_SUNNY_NOON, feedback_scores, TEST_RULES, TEST_SONGS)
    ids = [s["id"] for s in result["songs"]]
    assert ids[0] == "t4"                      # 一致0 ＋ いいね3 ＝ 3点で1位
    assert "いいね評価で加点" in result["songs"][0]["reason"]
    assert ids[1] == "t3"                      # t2 は 2点 − 2 ＝ 0点まで下がり、1点の t3 より下になる
    # （0点どうしの並び順は日付と場所で入れ替わるので、t2 が5曲に入るかどうかは決まっていない）


def test_real_data_files_can_be_loaded():
    """data/rules.json と data/songs.csv が読み込めて、推薦が最後まで動く（書き間違いの検出用）"""
    rules = recommender.load_rules()
    songs = recommender.load_songs()
    assert len(songs) > 0
    for song in songs:
        assert song["id"] != ""
    result = recommender.recommend({"place_type": "公園・自然", "weather": "晴れ", "time_of_day": "夕方"}, {}, rules, songs)
    assert len(result["songs"]) <= recommender.MAX_SONGS


# ---- 好きなジャンル（ログインで選んだジャンル）----

GENRE_SONGS = [
    {"id": "g1", "title": "曲1", "artist": "A1", "youtube_id": "", "moods": ["穏やか"], "genres": ["J-POP"]},
    {"id": "g2", "title": "曲2", "artist": "A2", "youtube_id": "", "moods": ["穏やか"], "genres": ["ロック", "J-POP"]},
    {"id": "g3", "title": "曲3", "artist": "A3", "youtube_id": "", "moods": ["穏やか"], "genres": []},
]


def test_liked_genre_raises_matching_songs():
    """好きなジャンルが ロック のとき、同じ点数の曲のうちロックの曲が1位になり、理由と内訳に出る"""
    result = recommender.recommend(PARK_SUNNY_NOON, {}, TEST_RULES, GENRE_SONGS, landmarks={}, genres=["ロック"])
    top = result["songs"][0]
    assert top["id"] == "g2"
    assert "好きなロックの曲" in top["reason"]
    assert ("好きなジャンル（ロック）", 3) in top["points"]


def test_genre_is_ignored_when_not_given():
    """ジャンルを渡さなければ、点数はジャンルなしのときと同じ"""
    without = recommender.recommend(PARK_SUNNY_NOON, {}, TEST_RULES, GENRE_SONGS, landmarks={})
    assert all("ジャンル" not in name for song in without["songs"] for name, _ in song["points"])


def test_genre_gives_same_bonus_even_if_two_genres_match():
    """曲のジャンルが2つ当てはまっても、加点は1回分（3点）だけ"""
    result = recommender.recommend(PARK_SUNNY_NOON, {}, TEST_RULES, GENRE_SONGS, landmarks={}, genres=["J-POP", "ロック"])
    top = [s for s in result["songs"] if s["id"] == "g2"][0]
    genre_points = [value for name, value in top["points"] if name.startswith("好きなジャンル")]
    assert genre_points == [3]


def test_real_songs_all_have_known_genres():
    """songs.csv の genres には、登録画面で選べるジャンルの名前だけが書かれている（書き間違いの検出用）"""
    from music import accounts

    for song in recommender.load_songs():
        assert song["genres"], song["title"] + " にジャンルがありません"
        assert set(song["genres"]) <= set(accounts.GENRES), song["title"]
