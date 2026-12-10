# 担当：音楽×地図の接続
# このファイルの役割：日本語版 Wikipedia の API から、推薦用タグの「下書き」と根拠を集める。
#   使う API：https://ja.wikipedia.org/w/api.php（MediaWiki Action API）
#     list=categorymembers … カテゴリに入っている記事・サブカテゴリの一覧
#     prop=categories      … 記事が入っているカテゴリ
#     prop=revisions       … 記事の冒頭部分（rvsection=0）。アーティスト名（Infobox）を読むためだけに使う
#     prop=coordinates     … 地名の記事の緯度・経度
#   歌詞サイトは使わない。歌詞の本文は扱わない。

import re
from urllib.parse import urlencode

from music.tools import tag_rules

API_URL = "https://ja.wikipedia.org/w/api.php"
BATCH = 50  # 1回の問い合わせでまとめて聞ける記事の数（API の上限）

# 曲の記事に使われる Infobox（アルバムなどは対象外）
SONG_INFOBOX = re.compile(r"\{\{\s*Infobox\s+(Single|Song)\b", re.IGNORECASE)


def api_url(**params):
    """
    何をする関数か：Wikipedia API の URL を作る。
    引数：params … API に渡すパラメータ
    戻り値：URL の文字列
    """
    params = {"format": "json", "formatversion": "2", **params}
    return API_URL + "?" + urlencode(params)


def category_members(category, fetch, member_type="page"):
    """
    何をする関数か：カテゴリに入っている記事（またはサブカテゴリ）の名前をすべて集める。
    引数：
        category    … カテゴリ名（「Category:」は付けない）
        fetch       … URL → 辞書 を返す関数（fetch.Fetcher）
        member_type … "page"（記事）か "subcat"（サブカテゴリ）
    戻り値：名前のリスト。サブカテゴリは「Category:」を除いた名前
    """
    names = []
    params = {"action": "query", "list": "categorymembers", "cmtitle": "Category:" + category,
              "cmtype": member_type, "cmlimit": 500}
    if member_type == "page":
        params["cmnamespace"] = 0
    while True:
        data = fetch(api_url(**params))
        for item in data.get("query", {}).get("categorymembers", []):
            title = item["title"]
            names.append(title[len("Category:"):] if title.startswith("Category:") else title)
        if "continue" not in data:
            return names
        params["cmcontinue"] = data["continue"]["cmcontinue"]


def page_details(titles, fetch):
    """
    何をする関数か：記事ごとに、入っているカテゴリと、冒頭部分の wikitext（Infobox がある部分）を取ってくる。
    引数：titles … 記事名のリスト、fetch … URL → 辞書 を返す関数
    戻り値：{記事名: {"categories": [カテゴリ名, ...], "wikitext": 冒頭部分}}
    """
    details = {title: {"categories": [], "wikitext": ""} for title in titles}
    for start in range(0, len(titles), BATCH):
        chunk = titles[start:start + BATCH]
        params = {"action": "query", "prop": "categories", "titles": "|".join(chunk),
                  "cllimit": "max", "clshow": "!hidden"}
        while True:
            data = fetch(api_url(**params))
            for page in data.get("query", {}).get("pages", []):
                if page["title"] in details:
                    details[page["title"]]["categories"] += [
                        c["title"].replace("Category:", "", 1) for c in page.get("categories", [])
                    ]
            if "continue" not in data:
                break
            params.update(data["continue"])

        data = fetch(api_url(action="query", prop="revisions", rvprop="content", rvslots="main", rvsection=0,
                             titles="|".join(chunk)))
        for page in data.get("query", {}).get("pages", []):
            revisions = page.get("revisions") or []
            if page["title"] in details and revisions:
                details[page["title"]]["wikitext"] = revisions[0].get("slots", {}).get("main", {}).get("content", "")
    return details


def place_coordinates(titles, fetch):
    """
    何をする関数か：地名の記事の緯度・経度を取ってくる。
    引数：titles … 記事名のリスト（例：["横浜市", "神奈川県"]）、fetch … URL → 辞書 を返す関数
    戻り値：{記事名: (緯度, 経度)}。座標の無い記事は入らない
    """
    found = {}
    for start in range(0, len(titles), BATCH):
        chunk = titles[start:start + BATCH]
        data = fetch(api_url(action="query", prop="coordinates", titles="|".join(chunk), colimit="max"))
        for page in data.get("query", {}).get("pages", []):
            coords = page.get("coordinates") or []
            if coords:
                found[page["title"]] = (round(coords[0]["lat"], 4), round(coords[0]["lon"], 4))
    return found


def _strip_markup(text):
    """wikitext の飾り（リンク・テンプレート・タグ）を外して、ふつうの文字にする。"""
    text = re.sub(r"<ref[^>]*/>|<ref.*?</ref>", "", text, flags=re.S)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"<br\s*/?>.*", "", text)            # 改行の後ろ（別名義など）は使わない
    text = re.sub(r"\[\[([^|\]#]+)(#[^|\]]*)?(\|[^\]]*)?\]\]", r"\1", text)   # [[記事#節|表示]] → 記事
    text = re.sub(r"\s*[(（][^()（）]*[)）]", "", text)    # 「ゆず (音楽グループ)」のような記事名の補足を外す
    text = re.sub(r"\{\{[^{}]*\}\}", "", text)
    text = re.sub(r"<[^>]+>", "", text)
    return text.strip(" 　'\"")


def parse_song_infobox(wikitext):
    """
    何をする関数か：曲の記事の Infobox から、アーティスト名を取り出す。
    引数：wikitext … 記事の本文
    戻り値：アーティスト名（文字列）。曲の Infobox が無ければ None
    """
    match = SONG_INFOBOX.search(wikitext or "")
    if not match:
        return None
    body = wikitext[match.start():]
    artist = re.search(r"\n[ \t]*\|[ \t]*(?:Artist|アーティスト)[ \t]*=[ \t]*([^\n]*)", body)
    if not artist:
        return ""
    return _strip_markup(artist.group(1))


def clean_title(page_title):
    """
    何をする関数か：記事名から曲名を作る（「クリスマス・イブ (山下達郎の曲)」→「クリスマス・イブ」）。
    引数：page_title … 記事名
    戻り値：曲名
    """
    return re.sub(r"\s*\([^()]*\)$", "", page_title).strip()


def has_japanese_script(text):
    """ひらがな・漢字が入っているか（カタカナだけの名前は海外のアーティストのこともあるので数えない）。"""
    return bool(re.search(r"[぀-ゟ一-鿿]", text or ""))


def is_japanese_song(categories, artist):
    """
    何をする関数か：邦楽かどうかを判定する。
    引数：categories … 記事が入っているカテゴリ名のリスト、artist … アーティスト名
    戻り値：True / False（日本に関係するカテゴリがあるか、アーティスト名にひらがな・漢字があれば邦楽とみなす）
    """
    if has_japanese_script(artist):
        return True
    return any(marker in category for category in categories for marker in tag_rules.JAPANESE_MARKERS)


def place_categories(fetch):
    """
    何をする関数か：ゆかりの地として使う「〇〇に関連する楽曲」のカテゴリを集める（都道府県・市と、その1段下）。
    引数：fetch … URL → 辞書 を返す関数
    戻り値：{カテゴリ名: 地名の情報 {"name", "page", "radius_km"}}
    """
    found = {}
    queue = []
    for root in tag_rules.PLACE_ROOT_CATEGORIES:
        queue += category_members(root, fetch, member_type="subcat")
    level_two = []
    for category in queue:
        if category in tag_rules.PLACE_CATEGORY_SKIP or not category.endswith(tag_rules.PLACE_CATEGORY_SUFFIX):
            continue
        found[category] = describe_place(category)
        level_two += category_members(category, fetch, member_type="subcat")
    for category in level_two:
        if category in tag_rules.PLACE_CATEGORY_SKIP or not category.endswith(tag_rules.PLACE_CATEGORY_SUFFIX):
            continue
        found.setdefault(category, describe_place(category))
    return found


def describe_place(category):
    """
    何をする関数か：「横浜市に関連する楽曲」から、地名・記事名・範囲を決める。
    引数：category … カテゴリ名
    戻り値：{"name": "横浜", "page": "横浜市", "radius_km": 8}
    """
    page = category[: -len(tag_rules.PLACE_CATEGORY_SUFFIX)]
    name = tag_rules.PLACE_NAME_ALIASES.get(page, page)
    if page.endswith("市"):
        name = tag_rules.PLACE_NAME_ALIASES.get(page, page[:-1])
    if name in tag_rules.PLACE_RADIUS_KM:
        radius = tag_rules.PLACE_RADIUS_KM[name]
    elif page.endswith(("都", "道", "府", "県")):
        radius = tag_rules.PREFECTURE_RADIUS_KM
    else:
        radius = tag_rules.CITY_RADIUS_KM
    return {"name": name, "page": page, "radius_km": radius}


def collect(fetch, log=print):
    """
    何をする関数か：Wikipedia から、邦楽の曲とタグの下書き・根拠を集める。
    引数：fetch … URL → 辞書 を返す関数、log … 進み具合を表示する関数
    戻り値：(曲のリスト, 地名の辞書)
            曲は {"title", "artist", "wikipedia", "tags": {列: {値: [根拠, ...]}}, "guesses": {列: {値: [根拠, ...]}}}
            地名は {地名: {"page", "radius_km"}}
    """
    topic_rules = dict(tag_rules.WIKIPEDIA_CATEGORY_TAGS)
    places = place_categories(fetch)
    log(f"Wikipedia：テーマのカテゴリ {len(topic_rules)} 個、ゆかりの地のカテゴリ {len(places)} 個を調べます")

    pages = {}  # 記事名 → この記事が入っている、対象のカテゴリ
    for category in list(topic_rules) + list(places):
        members = category_members(category, fetch)
        if not members:
            log(f"  注意：カテゴリ「{category}」に記事がありません（サブカテゴリだけのカテゴリか、名前が変わった可能性）")
        for title in members:
            pages.setdefault(title, set()).add(category)
    log(f"  記事 {len(pages)} 件の中身を確認します")

    details = page_details(sorted(pages), fetch)
    songs = []
    for title, categories in sorted(pages.items()):
        info = details.get(title, {})
        artist = parse_song_infobox(info.get("wikitext", ""))
        if not artist:
            continue  # 曲の記事ではない、またはアーティスト不明
        if not is_japanese_song(info.get("categories", []), artist):
            continue
        song = {"title": clean_title(title), "artist": artist, "wikipedia": title, "tags": {}, "guesses": {}}
        for category in sorted(categories):
            source = "Wikipedia:Category:" + category
            if category in places:
                _add(song["tags"], "places", places[category]["name"], source)
                continue
            for column, values in topic_rules[category].items():
                target = song["guesses"] if column == "moods_guess" else song["tags"]
                for value in values:
                    _add(target, "moods" if column == "moods_guess" else column, value, source)
        songs.append(song)
    place_info = {info["name"]: {"page": info["page"], "radius_km": info["radius_km"]} for info in places.values()}
    log(f"  邦楽の曲 {len(songs)} 曲が見つかりました")
    return songs, place_info


def _add(tags, column, value, source):
    """tags[列][値] に根拠を足す（同じ根拠は1回だけ）。"""
    sources = tags.setdefault(column, {}).setdefault(value, [])
    if source not in sources:
        sources.append(source)
