# 担当：音楽×地図の接続
# このファイルの役割：タグの下書きを集める道具（music/tools/）のテスト。
#   インターネットにはつながず、Wikipedia・Last.fm・iTunes の返事は偽物（下の FakeWeb）を使う。

import csv
import json
import os
import sys
from urllib.parse import parse_qs, urlparse

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from music import recommender  # noqa: E402
from music.tools import add_confirmed, collect_candidates, kahi, lastfm, tag_rules, wikipedia  # noqa: E402
from music.tools.fetch import Fetcher  # noqa: E402

# ---------------------------------------------------------------
# 偽物のインターネット
# ---------------------------------------------------------------
NATSU_TEXT = """{{Infobox Single
| Name = 夏の歌
| Artist = [[テスト歌手|てすとかしゅ]]<ref>注</ref>
}}
'''夏の歌'''は…。"""
# 全文検索「歌碑」の結果の抜粋（本物と同じく、一致した部分が <span> で囲まれている）
KAHI_SNIPPET = "2010年、[[鹿児島市]]谷山に<span class=\"searchmatch\">歌碑</span>が建てられた。"
YOKO_TEXT = """{{Infobox Song
| Artist = [[港バンド]]
}}"""
FOREIGN_TEXT = """{{Infobox Single
| Artist = [[ジョン・スミス]]
}}"""
ALBUM_TEXT = """{{Infobox Album
| Artist = [[テスト歌手]]
}}"""

CATEGORY_PAGES = {
    "夏を題材とした楽曲": ["夏の歌 (テスト歌手の曲)", "Summer Song", "夏のアルバム"],
    "8月を題材とした楽曲": ["夏の歌 (テスト歌手の曲)"],
    "失恋を題材とした楽曲": ["夏の歌 (テスト歌手の曲)"],
    "横浜市に関連する楽曲": ["港の夜"],
    "夜を題材とした楽曲": ["港の夜"],
}
SUBCATS = {
    "日本の都道府県に関連する楽曲": ["鹿児島県に関連する楽曲", "都道府県民歌"],
    "日本の都市に関連する楽曲": ["横浜市に関連する楽曲"],
}
PAGES = {
    "夏の歌 (テスト歌手の曲)": (NATSU_TEXT, ["2010年のシングル", "夏を題材とした楽曲"]),
    "Summer Song": (FOREIGN_TEXT, ["アメリカ合衆国の楽曲", "夏を題材とした楽曲"]),
    "夏のアルバム": (ALBUM_TEXT, ["日本のアルバム"]),
    "港の夜": (YOKO_TEXT, ["オリコン週間シングルチャート1位獲得作品"]),
}
COORDINATES = {"横浜市": (35.4437, 139.638), "鹿児島県": (31.5602, 130.5581)}


class FakeWeb:
    """URL を見て、それらしい JSON を返す偽物。呼ばれた URL を urls に記録する。"""

    def __init__(self, itunes=None, lastfm_tags=None):
        self.urls = []
        self.itunes = itunes or {}
        self.lastfm_tags = lastfm_tags or {}

    def __call__(self, url):
        self.urls.append(url)
        parsed = urlparse(url)
        q = {k: v[0] for k, v in parse_qs(parsed.query).items()}
        if "itunes.apple.com" in parsed.netloc:
            return {"results": self.itunes.get(q["term"], [])}
        if "audioscrobbler" in parsed.netloc:
            return {"toptags": {"tag": self.lastfm_tags.get(q["track"], [])}}
        if q.get("list") == "search":
            assert "歌碑" in q["srsearch"]
            hits = [{"title": "夏の歌 (テスト歌手の曲)", "snippet": KAHI_SNIPPET}] if "Single" in q["srsearch"] else []
            return {"query": {"search": hits}}
        if q.get("list") == "categorymembers":
            name = q["cmtitle"].replace("Category:", "")
            if q["cmtype"] == "subcat":
                titles = ["Category:" + c for c in SUBCATS.get(name, [])]
            else:
                titles = CATEGORY_PAGES.get(name, [])
            return {"query": {"categorymembers": [{"title": t} for t in titles]}}
        titles = q.get("titles", "").split("|")
        if q.get("prop") == "categories":
            return {"query": {"pages": [
                {"title": t, "categories": [{"title": "Category:" + c} for c in PAGES.get(t, ("", []))[1]]} for t in titles
            ]}}
        if q.get("prop") == "revisions":
            assert q.get("rvsection") == "0"   # 冒頭部分だけを取る
            return {"query": {"pages": [
                {"title": t, "revisions": [{"slots": {"main": {"content": PAGES.get(t, ("", []))[0]}}}]} for t in titles
            ]}}
        if q.get("prop") == "coordinates":
            return {"query": {"pages": [
                {"title": t, "coordinates": [{"lat": COORDINATES[t][0], "lon": COORDINATES[t][1]}]} if t in COORDINATES
                else {"title": t} for t in titles
            ]}}
        raise AssertionError("想定していない URL：" + url)


def collect(web=None):
    return wikipedia.collect(web or FakeWeb(), log=lambda *a: None)


# ---------------------------------------------------------------
# fetch.py
# ---------------------------------------------------------------
def test_fetcher_waits_between_requests_and_caches(tmp_path):
    clock = {"now": 100.0}
    waits = []
    opened = []

    def fake_open(url):
        opened.append(url)
        return json.dumps({"url": url})

    def fake_sleep(seconds):
        waits.append(seconds)
        clock["now"] += seconds

    fetcher = Fetcher(cache_dir=str(tmp_path), open_url=fake_open, sleep=fake_sleep, clock=lambda: clock["now"])
    fetcher("https://ja.wikipedia.org/w/api.php?a=1")
    fetcher("https://ja.wikipedia.org/w/api.php?a=2")          # 同じサイト → 1秒待つ
    assert waits == [1.0]
    fetcher("https://itunes.apple.com/search?term=x")           # 別のサイト → 待たない
    fetcher("https://itunes.apple.com/search?term=y")           # iTunes は3秒
    assert waits == [1.0, 3.0]
    assert fetcher("https://ja.wikipedia.org/w/api.php?a=1") == {"url": "https://ja.wikipedia.org/w/api.php?a=1"}
    assert len(opened) == 4                                      # 5回目はキャッシュから
    assert fetcher.network_calls == 4


def test_fetcher_retries_after_timeout(tmp_path):
    calls = []

    def flaky_open(url):
        calls.append(url)
        if len(calls) < 3:
            raise TimeoutError("The read operation timed out")
        return '{"ok": true}'

    waits = []
    fetcher = Fetcher(cache_dir=str(tmp_path), open_url=flaky_open, sleep=waits.append, clock=lambda: 0.0)
    assert fetcher("https://ja.wikipedia.org/w/api.php?x=1") == {"ok": True}
    assert len(calls) == 3 and waits == [10.0, 20.0]

    def broken_open(url):
        raise TimeoutError("down")

    with pytest.raises(TimeoutError):
        Fetcher(cache_dir=None, open_url=broken_open, sleep=lambda s: None, clock=lambda: 0.0)("https://x.test/a")


def test_user_agent_is_set():
    from music.tools import fetch
    assert "music-playlist" in fetch.USER_AGENT


# ---------------------------------------------------------------
# wikipedia.py
# ---------------------------------------------------------------
def test_parse_song_infobox_uses_link_target_and_drops_refs():
    assert wikipedia.parse_song_infobox(NATSU_TEXT) == "テスト歌手"
    assert wikipedia.parse_song_infobox(YOKO_TEXT) == "港バンド"
    assert wikipedia.parse_song_infobox(ALBUM_TEXT) is None


def test_parse_song_infobox_edge_cases():
    # Artist が空のとき、次の行（| alt Artist =）を読み違えない
    assert wikipedia.parse_song_infobox("{{Infobox Single\n| Artist =\n| alt Artist = x\n}}") == ""
    # 記事名の補足（音楽グループ・歌手 など）と、節へのリンクを外す
    assert wikipedia.parse_song_infobox("{{Infobox Single\n| Artist = [[ゆず (音楽グループ)|ゆず]]\n}}") == "ゆず"
    assert wikipedia.parse_song_infobox("{{Infobox Single\n| Artist = [[アッシャー (歌手)]] featuring [[ジージー (ラッパー)]]\n}}") == "アッシャー featuring ジージー"
    assert wikipedia.parse_song_infobox("{{Infobox Single\n| Artist = [[アイドリング!!! (アイドルグループ)#NEO|NEO]]\n}}") == "アイドリング!!!"


def test_foreign_artist_with_kanji_disambiguation_is_not_japanese():
    artist = wikipedia.parse_song_infobox("{{Infobox Single\n| Artist = [[アッシャー (歌手)]]\n}}")
    assert not wikipedia.is_japanese_song(["アメリカ合衆国の楽曲"], artist)


def test_clean_title():
    assert wikipedia.clean_title("クリスマス・イブ (山下達郎の曲)") == "クリスマス・イブ"
    assert wikipedia.clean_title("真夏の果実") == "真夏の果実"


def test_is_japanese_song():
    assert wikipedia.is_japanese_song([], "山下達郎")
    assert wikipedia.is_japanese_song(["オリコン週間シングルチャート1位獲得作品"], "YOASOBI")
    assert not wikipedia.is_japanese_song(["アメリカ合衆国の楽曲"], "ジョン・スミス")


def test_describe_place():
    assert wikipedia.describe_place("横浜市に関連する楽曲") == {"name": "横浜", "page": "横浜市", "radius_km": 8}
    assert wikipedia.describe_place("沖縄県に関連する楽曲") == {"name": "沖縄", "page": "沖縄県", "radius_km": 150}
    assert wikipedia.describe_place("神奈川県に関連する楽曲")["radius_km"] == tag_rules.PREFECTURE_RADIUS_KM


def test_collect_keeps_japanese_songs_with_tags_and_sources():
    songs, places = collect()
    by_title = {song["title"]: song for song in songs}
    assert set(by_title) == {"夏の歌", "港の夜"}                      # 海外の曲・アルバムは入らない
    natsu = by_title["夏の歌"]
    assert natsu["artist"] == "テスト歌手"
    assert natsu["tags"]["seasons"] == {
        "夏": ["Wikipedia:Category:夏を題材とした楽曲"], "8": ["Wikipedia:Category:8月を題材とした楽曲"],
    }
    assert natsu["guesses"]["moods"] == {"しっとり": ["Wikipedia:Category:失恋を題材とした楽曲"]}
    assert by_title["港の夜"]["tags"]["places"] == {"横浜": ["Wikipedia:Category:横浜市に関連する楽曲"]}
    assert places["横浜"] == {"page": "横浜市", "radius_km": 8}
    assert "都道府県民歌" not in str(places)


def test_kahi_snippets_strip_html():
    snippets = kahi.kahi_snippets(FakeWeb())
    assert snippets == {"夏の歌 (テスト歌手の曲)": "2010年、[[鹿児島市]]谷山に歌碑が建てられた。"}


# ---------------------------------------------------------------
# kahi.py・lastfm.py
# ---------------------------------------------------------------
def test_kahi_finds_place_near_monument_and_prefers_city_names():
    places = {"鹿児島県": {"page": "鹿児島県", "radius_km": 40}, "横浜": {"page": "横浜市", "radius_km": 8}}
    patterns = kahi.place_patterns(places)
    assert kahi.tags_for("2010年、[[鹿児島市]]谷山に歌碑が建てられた。", patterns) == {"places": {"鹿児島県": ["歌碑:鹿児島県"]}}
    assert kahi.tags_for("歌碑の話はあるが地名は無い", patterns) == {}
    assert kahi.tags_for("横浜市の公園に歌碑がある", patterns) == {"places": {"横浜": ["歌碑:横浜"]}}


def test_lastfm_maps_tags_with_enough_count():
    web = FakeWeb(lastfm_tags={"夏の歌": [
        {"name": "Summer", "count": 87}, {"name": "rain", "count": 5}, {"name": "j-pop", "count": 100},
    ]})
    tags = lastfm.tags_for("夏の歌", "テスト歌手", "dummy-key", web)
    assert tags == {"seasons": {"夏": ["Last.fm:Summer(87)"]}}                 # count 5 の rain は使わない
    assert "api_key=dummy-key" in web.urls[0]


def test_lastfm_is_skipped_without_key(monkeypatch):
    monkeypatch.delenv("LASTFM_API_KEY", raising=False)
    assert lastfm.api_key() is None


def test_lastfm_error_means_no_tags():
    assert lastfm.top_tags("x", "y", "k", lambda url: {"error": 6, "message": "Track not found"}) == []


# ---------------------------------------------------------------
# collect_candidates.py
# ---------------------------------------------------------------
def build(web=None, lastfm_key=None, existing=()):
    web = web or FakeWeb()
    songs, places = collect(web)
    texts = kahi.kahi_snippets(web)
    rules = recommender.load_rules()
    keys = {collect_candidates.song_key(t, a) for t, a in existing}
    return collect_candidates.build_candidates(songs, places, texts, rules, keys, lastfm_key, web, log=lambda *a: None)


def test_confidence_levels():
    assert collect_candidates.confidence({"seasons": {"夏": ["Wikipedia:Category:夏", "Last.fm:summer(80)"]}}) == "高"
    assert collect_candidates.confidence({"places": {"横浜": ["Wikipedia:Category:横浜", "歌碑:横浜"]}}) == "高"
    assert collect_candidates.confidence({"seasons": {"夏": ["Wikipedia:Category:夏", "Wikipedia:Category:夏の夜"]}}) == "中"
    assert collect_candidates.confidence({"moods": {"しっとり": ["推測:rules.json(雨)"]}}) == "低"


def test_candidate_rows_have_tags_sources_and_status():
    rows = {row["title"]: row for row in build()}
    natsu = rows["夏の歌"]
    assert natsu["seasons"] == "8|夏"
    assert natsu["source_seasons"] == "8: Wikipedia:Category:8月を題材とした楽曲 / 夏: Wikipedia:Category:夏を題材とした楽曲"
    assert natsu["moods"] == "しっとり"                                  # 失恋のカテゴリからの推測
    assert natsu["source_moods"].startswith("しっとり: Wikipedia:Category:失恋")
    assert natsu["places"] == "鹿児島県"                                  # 本文の歌碑の記述から
    assert natsu["source_places"] == "鹿児島県: 歌碑:鹿児島県"
    assert natsu["confidence"] == "中"
    assert natsu["status"] == "未確認"
    yoru = rows["港の夜"]
    assert (yoru["places"], yoru["times"]) == ("横浜", "夜")
    assert yoru["moods"]                                                  # rules.json から推測したムードが入る
    assert "推測:rules.json(夜)" in yoru["source_moods"]


def test_two_sources_agreeing_make_high_confidence():
    web = FakeWeb(lastfm_tags={"夏の歌": [{"name": "summer", "count": 60}, {"name": "ballad", "count": 30}]})
    rows = {row["title"]: row for row in build(web, lastfm_key="k")}
    natsu = rows["夏の歌"]
    assert natsu["confidence"] == "高"
    assert "Last.fm:summer(60)" in natsu["source_seasons"]
    assert natsu["moods"] == "しっとり" and "Last.fm:ballad(30)" in natsu["source_moods"]


def test_existing_songs_are_not_candidates():
    rows = build(existing=[("夏の歌", "テスト歌手")])
    assert [row["title"] for row in rows] == ["港の夜"]


def test_existence_check_marks_unknown_songs():
    web = FakeWeb(itunes={"夏の歌 テスト歌手": [
        {"trackName": "夏の歌", "artistName": "テスト歌手", "trackViewUrl": "https://music.apple.com/jp/x"},
    ]})
    rows = build(web)
    checked = collect_candidates.check_existence(rows, web, log=lambda *a: None)
    by_title = {row["title"]: row for row in rows}
    assert checked == 2
    assert by_title["夏の歌"]["apple_music"] == "https://music.apple.com/jp/x"
    assert by_title["夏の歌"]["status"] == "未確認"
    assert by_title["港の夜"]["status"] == "実在不明"


def test_existence_check_limit():
    rows = build()
    assert collect_candidates.check_existence(rows, FakeWeb(), limit=1, log=lambda *a: None) == 1


def test_written_csv_has_required_columns_and_keeps_human_edits(tmp_path):
    path = str(tmp_path / "candidates.csv")
    rows = build()
    collect_candidates.write_candidates(rows, path)
    saved = collect_candidates.read_csv(path)
    for column in ["id", "title", "artist", "youtube_id", "moods", "seasons", "times", "scenes", "places", "weathers",
                   "source_moods", "source_places", "confidence", "status"]:
        assert column in saved[0]
    # 人が「確認済み」に書き換えたあと、もう一度集め直しても消えない
    saved[0]["status"] = "確認済み"
    saved[0]["moods"] = "開放的"
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(saved[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(saved)
    merged = collect_candidates.keep_human_edits(build(), path)
    kept = [row for row in merged if row["title"] == saved[0]["title"]][0]
    assert (kept["status"], kept["moods"]) == ("確認済み", "開放的")


def test_landmark_candidates_only_new_places_with_coordinates(tmp_path):
    path = str(tmp_path / "landmark_candidates.csv")
    rows = build()
    _, places = collect()
    coordinates = wikipedia.place_coordinates(["横浜市"], FakeWeb())
    assert collect_candidates.write_landmark_candidates(rows, places, coordinates, ["鎌倉"], path) == 1
    saved = collect_candidates.read_csv(path)
    assert saved[0]["name"] == "横浜" and saved[0]["lat"] == "35.4437" and saved[0]["radius_km"] == "8"
    assert collect_candidates.write_landmark_candidates(rows, places, coordinates, ["横浜"], path) == 0


def test_lyrics_are_never_written(tmp_path):
    """記事の本文（wikitext）は CSV に書き出さない"""
    path = str(tmp_path / "candidates.csv")
    collect_candidates.write_candidates(build(), path)
    text = open(path, encoding="utf-8").read()
    assert "歌碑が建てられた" not in text and "Infobox" not in text


# ---------------------------------------------------------------
# add_confirmed.py
# ---------------------------------------------------------------
SONGS_HEAD = "# コメント\nid,title,artist,youtube_id,moods,seasons,times,scenes,places,weathers\n"


def write(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def make_files(tmp_path, candidate_rows):
    songs = tmp_path / "songs.csv"
    write(songs, SONGS_HEAD + "s001,既存の曲,既存歌手,,穏やか,,,,,\ns052,もう1曲,既存歌手,,開放的,,,,,\n")
    marks = tmp_path / "landmarks.csv"
    write(marks, "name,lat,lon,radius_km\n鎌倉,35.3192,139.5467,4\n")
    place_candidates = tmp_path / "landmark_candidates.csv"
    write(place_candidates, "name,lat,lon,radius_km,source\n横浜,35.4437,139.638,8,Wikipedia:横浜市\n"
                            "札幌,43.06,141.35,8,Wikipedia:札幌市\n")
    candidates = tmp_path / "candidates.csv"
    collect_candidates.write_candidates(candidate_rows, str(candidates))
    return {"candidates_path": str(candidates), "songs_path": str(songs), "landmarks_path": str(marks),
            "landmark_candidates_path": str(place_candidates)}


def candidate(title, artist, status="確認済み", **tags):
    row = {column: "" for column in collect_candidates.CANDIDATE_COLUMNS}
    row.update({"title": title, "artist": artist, "status": status, "confidence": "中", "moods": "しっとり"})
    row.update(tags)
    return row


def test_add_confirmed_appends_only_confirmed_valid_new_rows(tmp_path):
    paths = make_files(tmp_path, [
        candidate("港の夜", "港バンド", places="横浜", times="夜"),
        candidate("夏の歌", "テスト歌手", seasons="7|8|12/24"),
        candidate("未確認の曲", "誰か", status="未確認"),
        candidate("除外の曲", "誰か", status="除外"),
        candidate("既存の曲", "既存歌手"),                         # 重複
        candidate("間違いの曲", "誰か", times="深夜"),             # 決まっていない値
        candidate("地名なし", "誰か", places="どこか"),            # 地名の候補が無い
    ])
    logs = []
    result = add_confirmed.add_confirmed(log=logs.append, **paths)
    assert result == {"added": 2, "duplicates": 1, "invalid": 2, "places": 1}

    songs = recommender.load_songs(paths["songs_path"])
    assert [(s["id"], s["title"]) for s in songs[-2:]] in ([("s053", "港の夜"), ("s054", "夏の歌")],
                                                         [("s053", "夏の歌"), ("s054", "港の夜")])
    assert open(paths["songs_path"], encoding="utf-8").read().startswith("# コメント\n")   # コメントはそのまま
    marks = open(paths["landmarks_path"], encoding="utf-8").read()
    assert "横浜,35.4437,139.638,8" in marks and "札幌" not in marks
    assert any("深夜" in line for line in logs)

    # もう一度実行しても、同じ曲は増えない
    again = add_confirmed.add_confirmed(log=lambda *a: None, **paths)
    assert again["added"] == 0 and again["duplicates"] == 3


def test_add_confirmed_dry_run_changes_nothing(tmp_path):
    paths = make_files(tmp_path, [candidate("港の夜", "港バンド", places="横浜")])
    before = open(paths["songs_path"], encoding="utf-8").read()
    result = add_confirmed.add_confirmed(dry_run=True, log=lambda *a: None, **paths)
    assert result["added"] == 1
    assert open(paths["songs_path"], encoding="utf-8").read() == before


@pytest.mark.parametrize("value,ok", [("夏", True), ("7", True), ("12/24", True), ("13", False), ("夏休み", False)])
def test_valid_season(value, ok):
    assert add_confirmed.valid_season(value) is ok


def test_rule_values_are_all_allowed():
    """タグの読み替え表に、songs.csv で使えない値が混ざっていない"""
    for rules in (tag_rules.WIKIPEDIA_CATEGORY_TAGS, tag_rules.LASTFM_TAGS):
        for rule in rules.values():
            for column, values in rule.items():
                column = "moods" if column == "moods_guess" else column
                for value in values:
                    if column == "seasons":
                        assert add_confirmed.valid_season(value), value
                    else:
                        assert value in tag_rules.ALLOWED[column], value
