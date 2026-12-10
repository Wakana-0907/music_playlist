# 担当：音楽×地図の接続
# このファイルの役割：歌碑（曲の歌詞やタイトルを刻んだ石碑）の記述から、ゆかりの地の根拠を集める。
#   緯度・経度つきの歌碑の一覧は、公開されていて機械的に使えるものが見つからなかった（2026年12月に確認）。
#   そこで、Wikipedia の全文検索（CirrusSearch）で「歌碑」と書かれた曲の記事を探し、
#   検索結果の抜粋（「歌碑」の前後の数十文字）に知っている地名があれば、その地名を「歌碑:〇〇」という根拠にする。
#     検索式：insource:"歌碑" hastemplate:"Infobox Single"（と "Infobox Song"）
#   抜粋はその場で地名を探すだけに使い、保存しない。歌碑の文面（歌詞）は読まない。

import html
import re

from music.tools import wikipedia

SEARCH_QUERIES = ['insource:"歌碑" hastemplate:"Infobox Single"', 'insource:"歌碑" hastemplate:"Infobox Song"']

WINDOW = 80  # 「歌碑」の前後、何文字以内の地名を探すか


def place_patterns(place_info, extra_names=()):
    """
    何をする関数か：本文から探す地名の一覧を作る。
    引数：
        place_info  … {地名: {"page": 記事名, ...}}（wikipedia.collect() の戻り値）
        extra_names … ほかに探したい地名（landmarks.csv の名前など）
    戻り値：[(本文に書かれる形, 地名), ...]。長いものから順（「鹿児島市」を「鹿児島」より先に探す）
    """
    patterns = {}
    for name, info in place_info.items():
        patterns[info["page"]] = name
        patterns.setdefault(name, name)
    for name in extra_names:
        patterns.setdefault(name, name)
    # 都道府県は「県」などを付けずに書かれることも多い（「鹿児島市谷山」→ 鹿児島県）。市の名前を優先する
    for name, info in place_info.items():
        page = info["page"]
        if page.endswith(("県", "府", "都")) and len(page) > 2:
            patterns.setdefault(page[:-1], name)
    return sorted(patterns.items(), key=lambda item: -len(item[0]))


def places_near_kahi(wikitext, patterns):
    """
    何をする関数か：本文の「歌碑」の近くに書かれた地名を探す。
    引数：wikitext … 記事の本文、patterns … place_patterns() の戻り値
    戻り値：見つかった地名のリスト（重複なし）
    """
    found = []
    for match in re.finditer("歌碑", wikitext or ""):
        window = wikitext[max(0, match.start() - WINDOW): match.end() + WINDOW]
        for text, name in patterns:
            if text and text in window and name not in found:
                found.append(name)
                window = window.replace(text, "")  # 「鹿児島市」を見つけたら「鹿児島」で二重に数えない
    return found


def tags_for(wikitext, patterns):
    """
    何をする関数か：歌碑の記述を、places のタグの根拠にする。
    引数：wikitext … 記事の本文、patterns … place_patterns() の戻り値
    戻り値：{"places": {地名: ["歌碑:地名"]}}。見つからなければ {}
    """
    names = places_near_kahi(wikitext, patterns)
    if not names:
        return {}
    return {"places": {name: ["歌碑:" + name] for name in names}}


def kahi_snippets(fetch):
    """
    何をする関数か：「歌碑」と書かれた曲の記事を全文検索で探し、記事ごとの抜粋を集める。
    引数：fetch … URL → 辞書 を返す関数
    戻り値：{記事名: 抜粋の文字列（HTML のタグを外したもの）}
    """
    found = {}
    for query in SEARCH_QUERIES:
        offset = 0
        while True:
            data = fetch(wikipedia.api_url(action="query", list="search", srsearch=query, srnamespace=0,
                                           srlimit=500, sroffset=offset, srprop="snippet"))
            for item in data.get("query", {}).get("search", []):
                text = html.unescape(re.sub(r"<[^>]+>", "", item.get("snippet", "")))
                found[item["title"]] = (found.get(item["title"], "") + " " + text).strip()
            if "continue" not in data:
                break
            offset = data["continue"]["sroffset"]
    return found
