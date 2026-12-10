# 担当：音楽×地図の接続
# このファイルの役割：音楽アプリへのリンク作り（music/links.py）と自動入力（music/fill_links.py）のテスト。
#   インターネットにはつながず、API の返事は偽物（FAKE_...）を使う。

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from music import fill_links, links  # noqa: E402

SONG = {"id": "s001", "title": "マリーゴールド", "artist": "あいみょん", "youtube_id": "", "moods": []}


def test_every_service_gets_a_link_even_with_no_data():
    result = links.build_links(SONG, song_links={})
    assert [item["service"] for item in result] == [s["key"] for s in links.SERVICES]
    assert all(item["direct"] is False for item in result)
    spotify = [item for item in result if item["service"] == "spotify"][0]
    assert spotify["url"].startswith("https://open.spotify.com/search/")
    assert "%E3%83%9E" in spotify["url"]  # 曲名が URL 用に変換されている


def test_known_urls_and_youtube_id_become_direct_links():
    song = dict(SONG, youtube_id="abcdefghijk")
    song_links = {"s001": {"spotify": "https://open.spotify.com/track/XYZ123"}}
    result = {item["service"]: item for item in links.build_links(song, song_links)}
    assert result["spotify"] == {"service": "spotify", "label": "Spotify", "url": "https://open.spotify.com/track/XYZ123", "direct": True}
    assert result["youtube_music"]["url"] == "https://music.youtube.com/watch?v=abcdefghijk"
    assert result["apple_music"]["direct"] is False


def test_players():
    song = dict(SONG, youtube_id="abcdefghijk")
    song_links = {"s001": {"spotify": "https://open.spotify.com/intl-ja/track/XYZ123?si=1", "apple_preview": "https://example.com/a.m4a"}}
    players = links.build_players(song, song_links)
    assert players == {
        "youtube_embed": "https://www.youtube.com/embed/abcdefghijk",
        "spotify_embed": "https://open.spotify.com/embed/track/XYZ123",
        "apple_preview": "https://example.com/a.m4a",
    }
    assert links.build_players(SONG, {}) == {"youtube_embed": None, "spotify_embed": None, "apple_preview": None}


def test_song_links_file_round_trip(tmp_path):
    path = str(tmp_path / "song_links.csv")
    data = {"s001": {"spotify": "https://open.spotify.com/track/A", "apple_music": "https://music.apple.com/jp/x"}, "s002": {}}
    links.save_song_links(data, ["s001", "s002"], path=path)
    assert links.load_song_links(path=path) == data


def test_real_song_links_file_can_be_loaded():
    loaded = links.load_song_links()
    assert "s001" in loaded


def fake_fetch(url):
    return {"results": [
        {"trackName": "マリーゴールド", "artistName": "別の人", "trackViewUrl": "https://music.apple.com/jp/wrong", "previewUrl": "https://audio/wrong.m4a"},
        {"trackName": "裸の心", "artistName": "あいみょん", "trackViewUrl": "https://music.apple.com/jp/other", "previewUrl": "https://audio/other.m4a"},
        {"trackName": "マリーゴールド", "artistName": "あいみょん", "trackViewUrl": "https://music.apple.com/jp/right", "previewUrl": "https://audio/p.m4a"},
    ]}


def test_fill_links_uses_only_matching_artist_and_keeps_existing():
    data = {"s001": {"apple_music": "https://music.apple.com/jp/handmade"}}
    filled = fill_links.fill_links([SONG], data, fetch=fake_fetch, wait=0)
    assert data["s001"]["apple_music"] == "https://music.apple.com/jp/handmade"  # 手で入れた URL は消さない
    assert data["s001"]["apple_preview"] == "https://audio/p.m4a"  # 曲名とアーティスト名の両方が一致した曲のものだけ
    assert filled == 1


def test_fill_links_keeps_going_when_api_fails():
    def broken_fetch(url):
        raise OSError("network down")
    data = {}
    assert fill_links.fill_links([SONG], data, fetch=broken_fetch, wait=0) == 0
    assert data == {"s001": {}}


def test_same_title():
    assert fill_links.same_title("さくら（独唱）", "さくら(独唱)")
    assert fill_links.same_title("Rain", "Rain (Remastered)")
    assert not fill_links.same_title("Rain", "Brain")
    assert not fill_links.same_title("", "Rain")


def test_same_artist():
    assert fill_links.same_artist("Mrs. GREEN APPLE", "Mrs.GREEN APPLE")
    assert fill_links.same_artist("あいみょん", "あいみょん & 菅田将暉")
    assert not fill_links.same_artist("あいみょん", "米津玄師")
    assert not fill_links.same_artist("", "米津玄師")
