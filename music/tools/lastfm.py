# 担当：音楽×地図の接続
# このファイルの役割：Last.fm の「タグ」（利用者が曲に付けた言葉）から、タグの下書きの根拠を集める。
#   使う API：track.getTopTags（https://www.last.fm/api/show/track.getTopTags）
#     必要なもの：track（曲名）、artist（アーティスト名）、api_key
#     返事：{"toptags": {"tag": [{"name": "summer", "count": 87}, ...]}}  count は 0〜100
#   API キーは環境変数 LASTFM_API_KEY から読む。無ければこの情報源は使わない（エラーにはしない）。
#   キーはファイルに書かない・表示しない。

import os
from urllib.parse import urlencode

from music.tools import tag_rules

API_URL = "https://ws.audioscrobbler.com/2.0/"


def api_key():
    """
    何をする関数か：環境変数から Last.fm の API キーを読む。
    引数：なし
    戻り値：キーの文字列。設定されていなければ None
    """
    return os.environ.get("LASTFM_API_KEY") or None


def top_tags(title, artist, key, fetch):
    """
    何をする関数か：1曲に付けられたタグを取ってくる。
    引数：title … 曲名、artist … アーティスト名、key … API キー、fetch … URL → 辞書 を返す関数
    戻り値：[(タグ名, count), ...]。曲が見つからなければ空のリスト
    """
    url = API_URL + "?" + urlencode({
        "method": "track.gettoptags", "track": title, "artist": artist,
        "autocorrect": 1, "api_key": key, "format": "json",
    })
    data = fetch(url)
    if "error" in data:
        return []
    tags = data.get("toptags", {}).get("tag", [])
    if isinstance(tags, dict):  # タグが1つだけのときは配列ではなく1件で返ってくる
        tags = [tags]
    return [(str(tag.get("name", "")), int(tag.get("count", 0) or 0)) for tag in tags]


def tags_for(title, artist, key, fetch):
    """
    何をする関数か：Last.fm のタグを songs.csv のタグに読み替える。
    引数：title, artist, key, fetch … top_tags() と同じ
    戻り値：{列: {値: [根拠, ...]}}（例：{"seasons": {"夏": ["Last.fm:summer(87)"]}}）
    """
    found = {}
    for name, count in top_tags(title, artist, key, fetch):
        rule = tag_rules.LASTFM_TAGS.get(name.strip().lower())
        if rule is None or count < tag_rules.LASTFM_MIN_COUNT:
            continue
        for column, values in rule.items():
            for value in values:
                sources = found.setdefault(column, {}).setdefault(value, [])
                sources.append(f"Last.fm:{name}({count})")
    return found
