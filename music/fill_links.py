# 担当：音楽×地図の接続
# このファイルの役割：songs.csv の曲を、キー不要の無料 API で検索して、
#   data/song_links.csv の Apple Music（曲ページ・30秒試聴）と Deezer の欄を自動で埋める道具。
#   - すでに何か書いてある欄は上書きしない（手で入れた URL を消さない）
#   - 見つかった曲のアーティスト名が songs.csv と一致したときだけ書く（別の曲を拾わないため）
#   Spotify・YouTube などはキー（開発者登録）が必要なため自動では埋めない。手で書くか、検索リンクのままにする。
#
# 使い方：リポジトリのフォルダ（music_playlist）で
#     python -m music.fill_links
#   曲が多いと API の回数制限にかからないよう1曲ごとに少し待つので、100曲で5分ほどかかる。

import json
import time
import unicodedata
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from music import recommender
from music.links import LINKS_PATH, load_song_links, make_query, save_song_links

ITUNES_SEARCH_URL = "https://itunes.apple.com/search"
DEEZER_SEARCH_URL = "https://api.deezer.com/search"

# 1曲ごとに待つ秒数（iTunes の検索 API は1分に20回程度までが目安）
WAIT_SECONDS = 3


def fetch_json(url):
    """
    何をする関数か：URL を開いて、返ってきた JSON を辞書にする。
    引数：url … 開く URL
    戻り値：辞書
    """
    request = Request(url, headers={"User-Agent": "music-playlist-student-app"})
    with urlopen(request, timeout=10) as response:
        return json.loads(response.read().decode("utf-8"))


def normalize(text):
    """
    何をする関数か：比べやすいように、全角・半角や大文字・小文字、空白の違いをなくす。
    引数：text … 文字列
    戻り値：そろえた文字列（例："Mrs. GREEN APPLE" → "mrs.greenapple"）
    """
    return unicodedata.normalize("NFKC", text or "").lower().replace(" ", "")


def same_artist(expected, found):
    """
    何をする関数か：検索で見つかったアーティスト名が、songs.csv のアーティスト名と同じか確かめる。
    引数：expected … songs.csv のアーティスト名、found … 検索結果のアーティスト名
    戻り値：True / False（「あいみょん」と「あいみょん & 〇〇」のような共演も True）
    """
    a = normalize(expected)
    b = normalize(found)
    return a != "" and b != "" and (a in b or b in a)


def search_itunes(song, fetch=fetch_json):
    """
    何をする関数か：iTunes（Apple Music）で曲を探す。
    引数：song … 曲の辞書、fetch … JSON を取りに行く関数（テストで差し替える）
    戻り値：{"apple_music": 曲ページの URL, "apple_preview": 試聴の URL}。見つからなければ {}
    """
    url = ITUNES_SEARCH_URL + "?" + urlencode({"term": make_query(song), "country": "JP", "entity": "song", "limit": 5})
    for item in fetch(url).get("results", []):
        if same_artist(song["artist"], item.get("artistName", "")):
            found = {"apple_music": item.get("trackViewUrl", "")}
            if item.get("previewUrl"):
                found["apple_preview"] = item["previewUrl"]
            return found
    return {}


def search_deezer(song, fetch=fetch_json):
    """
    何をする関数か：Deezer で曲を探す。
    引数：song … 曲の辞書、fetch … JSON を取りに行く関数（テストで差し替える）
    戻り値：{"deezer": 曲ページの URL}。見つからなければ {}
    """
    url = DEEZER_SEARCH_URL + "?" + urlencode({"q": make_query(song), "limit": 5})
    for item in fetch(url).get("data", []):
        if same_artist(song["artist"], (item.get("artist") or {}).get("name", "")):
            return {"deezer": item.get("link", "")}
    return {}


def fill_links(songs, links, fetch=fetch_json, wait=WAIT_SECONDS):
    """
    何をする関数か：全曲を検索して、空いている欄だけを埋める。
    引数：
        songs … recommender.load_songs() の戻り値
        links … load_song_links() の戻り値（この辞書を書き換える）
        fetch … JSON を取りに行く関数（テストで差し替える）
        wait  … 1曲ごとに待つ秒数
    戻り値：新しく埋めた欄の数
    """
    filled = 0
    for song in songs:
        row = links.setdefault(song["id"], {})
        found = {}
        for search in (search_itunes, search_deezer):
            try:
                found.update(search(song, fetch=fetch))
            except Exception as e:
                # 1つの API が失敗しても、他の曲・他の API は続ける
                print("検索に失敗しました：", song["id"], search.__name__, e)
        for column, url in found.items():
            if url and not row.get(column):
                row[column] = url
                filled += 1
        if wait:
            time.sleep(wait)
    return filled


def main():
    songs = recommender.load_songs()
    links = load_song_links()
    print(len(songs), "曲を検索します…")
    filled = fill_links(songs, links)
    save_song_links(links, [song["id"] for song in songs])
    print(filled, "か所を埋めて", LINKS_PATH, "に保存しました")


if __name__ == "__main__":
    main()
