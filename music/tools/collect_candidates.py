# 担当：音楽×地図の接続
# このファイルの役割：公開されている情報源から、邦楽の候補曲と「タグの下書き」「その根拠」を集め、
#   data/candidates.csv に書き出す。人はこのファイルを見て確認・修正し、status を「確認済み」か「除外」にする。
#   songs.csv は書き換えない（確認済みの行を songs.csv に足すのは add_confirmed.py）。
#
#   情報源：
#     Wikipedia（日本語版）… 「〜を題材とした楽曲」「日本のクリスマスソング」「〇〇に関連する楽曲」のカテゴリ
#     Last.fm             … 曲に付けられたタグ（環境変数 LASTFM_API_KEY があるときだけ）
#     歌碑                … Wikipedia の記事本文で「歌碑」の近くに書かれた地名
#   実在の確認：music/fill_links.py の search_itunes()（曲名とアーティスト名の両方が一致したときだけ OK）
#
# 使い方：リポジトリのフォルダ（music_playlist）で
#     python -m music.tools.collect_candidates                 … 集めて、全曲の実在を確認する（1曲3秒）
#     python -m music.tools.collect_candidates --check-limit 100 … 実在の確認を100曲までにする（残りは次回）
#     python -m music.tools.collect_candidates --no-check      … 実在の確認をしない
#   結果は music/tools/cache に保存されるので、2回目以降はネットにつながず速く終わる（続きから確認できる）。

import argparse
import csv
import os

from music import fill_links, landmarks, recommender
from music.tools import kahi, lastfm, tag_rules, wikipedia
from music.tools.fetch import Fetcher

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
CANDIDATES_PATH = os.path.join(DATA_DIR, "candidates.csv")
LANDMARK_CANDIDATES_PATH = os.path.join(DATA_DIR, "landmark_candidates.csv")

SONG_COLUMNS = ["id", "title", "artist", "youtube_id"] + tag_rules.TAG_COLUMNS
SOURCE_COLUMNS = ["source_" + column for column in tag_rules.TAG_COLUMNS]
EXTRA_COLUMNS = ["confidence", "status", "apple_music", "wikipedia"]
CANDIDATE_COLUMNS = SONG_COLUMNS + SOURCE_COLUMNS + EXTRA_COLUMNS

# status の値
UNCHECKED = "未確認"
CONFIRMED = "確認済み"
EXCLUDED = "除外"
NOT_FOUND = "実在不明"
HUMAN_STATUSES = {CONFIRMED, EXCLUDED}

# 根拠の種類（「Wikipedia:…」の「:」より前）。「推測」は信頼度に数えない
REAL_SOURCES = {"Wikipedia", "Last.fm", "歌碑"}
MAX_MOODS = 3


def song_key(title, artist):
    """
    何をする関数か：重複を見つけるための鍵を作る（全角・半角、大文字・小文字、空白の違いをなくす）。
    引数：title … 曲名、artist … アーティスト名
    戻り値：(曲名, アーティスト名) をそろえたもの
    """
    return (fill_links.normalize(title), fill_links.normalize(artist))


def merge_tags(target, extra):
    """
    何をする関数か：{列: {値: [根拠]}} を、もう1つの同じ形の辞書と合わせる。
    引数：target … 書き足される辞書、extra … 足す辞書
    戻り値：なし（target を書き換える）
    """
    for column, values in extra.items():
        for value, sources in values.items():
            current = target.setdefault(column, {}).setdefault(value, [])
            for source in sources:
                if source not in current:
                    current.append(source)


def guess_moods(tags, rules):
    """
    何をする関数か：場面・天気・時間帯のタグから、rules.json の表を使ってムードを推測する。
    引数：tags … {列: {値: [根拠]}}、rules … recommender.load_rules() の戻り値
    戻り値：{"moods": {ムード: ["推測:rules.json(海・川沿い)", ...]}}（上位2つまで）
    """
    scores = {}
    reasons = {}
    for column, rule_key in (("scenes", "place_type"), ("weathers", "weather"), ("times", "time_of_day")):
        for value in tags.get(column, {}):
            for mood, points in rules.get(rule_key, {}).get(value, {}).items():
                scores[mood] = scores.get(mood, 0) + points
                reasons.setdefault(mood, []).append(f"推測:rules.json({value})")
    top = sorted((mood for mood in scores if scores[mood] > 0), key=lambda mood: -scores[mood])[:2]
    return {"moods": {mood: reasons[mood] for mood in top}} if top else {}


def source_family(source):
    """根拠の種類（「Last.fm:summer(87)」→「Last.fm」）。"""
    return source.split(":", 1)[0]


def confidence(tags):
    """
    何をする関数か：タグの下書きの信頼度を決める。
    引数：tags … {列: {値: [根拠]}}（推測のムードも含めてよい）
    戻り値："高"（同じタグを2種類以上の情報源が支えている）/ "中"（情報源が1種類）/ "低"（推測だけ）
    """
    best = 0
    for values in tags.values():
        for sources in values.values():
            families = {source_family(source) for source in sources} & REAL_SOURCES
            best = max(best, len(families))
    return "高" if best >= 2 else ("中" if best == 1 else "低")


def sort_values(column, values):
    """値を見やすい順に並べる（seasons は 月・日付 → 季節名、ほかは決まった順）。"""
    if column == "seasons":
        def key(value):
            if value in ("春", "夏", "秋", "冬"):
                return (2, "春夏秋冬".index(value), 0)
            month, _, day = value.partition("/")
            return (1 if day else 0, int(month), int(day or 0))
        return sorted(values, key=key)
    order = tag_rules.ALLOWED.get(column)
    if order:
        return sorted(values, key=lambda value: order.index(value) if value in order else len(order))
    return sorted(values)


def to_row(song, tags, guesses):
    """
    何をする関数か：1曲分の candidates.csv の行を作る。
    引数：song … 曲の辞書、tags … 情報源から集めたタグ、guesses … 推測したタグ
    戻り値：{列名: 文字列} の辞書
    """
    row = {"title": song["title"], "artist": song["artist"], "youtube_id": "", "wikipedia": song["wikipedia"]}
    shown = {column: dict(values) for column, values in tags.items()}
    if not shown.get("moods"):
        shown["moods"] = dict(guesses.get("moods", {}))
    for column in tag_rules.TAG_COLUMNS:
        values = shown.get(column, {})
        allowed = tag_rules.ALLOWED.get(column)
        names = [value for value in values if allowed is None or value in allowed]
        names = sort_values(column, names)
        if column == "moods":
            names = names[:MAX_MOODS]
        row[column] = "|".join(names)
        row["source_" + column] = " / ".join(f"{value}: {'、'.join(values[value])}" for value in names)
    row["confidence"] = confidence(tags)
    row["status"] = UNCHECKED
    row["apple_music"] = ""
    return row


def build_candidates(wiki_songs, place_info, kahi_texts, rules, existing_keys, lastfm_key=None, fetch=None,
                     extra_place_names=(), log=print):
    """
    何をする関数か：情報源ごとの結果をまとめ、candidates.csv の行のリストを作る（実在の確認はまだ）。
    引数：
        wiki_songs, place_info … wikipedia.collect() の戻り値
        kahi_texts        … kahi.kahi_snippets() の戻り値（{記事名: 歌碑の前後の抜粋}）
        rules             … recommender.load_rules() の戻り値（ムードの推測に使う）
        existing_keys     … songs.csv にすでにある曲の song_key() の集合（重複は候補にしない）
        lastfm_key, fetch … Last.fm を使うときのキーと、URL → 辞書 を返す関数
        extra_place_names … 歌碑の近くで探す地名（landmarks.csv の名前など）
    戻り値：行のリスト
    """
    patterns = kahi.place_patterns(place_info, extra_place_names)
    rows = []
    seen = set()
    skipped_existing = 0
    for song in wiki_songs:
        key = song_key(song["title"], song["artist"])
        if key in existing_keys:
            skipped_existing += 1
            continue
        if key in seen:
            continue
        seen.add(key)
        tags = {}
        merge_tags(tags, song["tags"])
        merge_tags(tags, kahi.tags_for(kahi_texts.get(song["wikipedia"], ""), patterns))
        if lastfm_key:
            try:
                merge_tags(tags, lastfm.tags_for(song["title"], song["artist"], lastfm_key, fetch))
            except Exception as e:
                log(f"  Last.fm の取得に失敗：{song['title']}（{e}）")
        guesses = {}
        merge_tags(guesses, song.get("guesses", {}))
        merge_tags(guesses, guess_moods(tags, rules))
        rows.append(to_row(song, tags, guesses))
    log(f"  songs.csv にすでにある曲 {skipped_existing} 曲は候補から外しました")
    return rows


def check_existence(rows, fetch, limit=None, log=print):
    """
    何をする関数か：iTunes（Apple Music）で曲が実在するか確かめ、見つからない曲の status を「実在不明」にする。
    引数：rows … 行のリスト、fetch … URL → 辞書 を返す関数、limit … 確かめる曲数の上限（None ならすべて）
    戻り値：確かめた曲数
    """
    checked = 0
    for row in rows:
        if row["status"] != UNCHECKED or row.get("apple_music"):
            continue
        if limit is not None and checked >= limit:
            break
        try:
            found = fill_links.search_itunes({"title": row["title"], "artist": row["artist"]}, fetch=fetch)
        except Exception as e:
            log(f"  実在の確認に失敗（あとで再実行）：{row['title']}（{e}）")
            continue
        checked += 1
        if found:
            row["apple_music"] = found.get("apple_music", "")
        else:
            row["status"] = NOT_FOUND
    return checked


def keep_human_edits(rows, path):
    """
    何をする関数か：前回の candidates.csv で人が「確認済み」「除外」にした行は、その内容を残す。
    引数：rows … 今回作った行のリスト、path … 前回の candidates.csv
    戻り値：人の確認を反映した行のリスト
    """
    if not os.path.exists(path):
        return rows
    previous = {}
    for row in read_csv(path):
        if row.get("status") in HUMAN_STATUSES:
            previous[song_key(row["title"], row["artist"])] = row
    merged = []
    for row in rows:
        old = previous.pop(song_key(row["title"], row["artist"]), None)
        merged.append(old if old else row)
    merged += previous.values()  # 情報源から消えても、人が確認した行は残す
    return merged


def read_csv(path):
    """
    何をする関数か：CSV を読み込む（「#」で始まる行はコメント）。
    引数：path … ファイルの場所
    戻り値：{列名: 値} のリスト
    """
    with open(path, encoding="utf-8-sig", newline="") as f:
        lines = [line for line in f if line.strip() and not line.startswith("#")]
    return list(csv.DictReader(lines))


def write_candidates(rows, path=CANDIDATES_PATH):
    """
    何をする関数か：candidates.csv を書き出す。id は c0001 からの続き番号。
    引数：rows … 行のリスト、path … 書き出す場所
    戻り値：なし
    """
    order = {"高": 0, "中": 1, "低": 2}
    rows = sorted(rows, key=lambda row: (row["status"] != UNCHECKED, order.get(row["confidence"], 3), row["artist"], row["title"]))
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write("# 担当：音楽×地図の接続　このファイルの役割：songs.csv に足す曲の下書き。"
                "人が確認して status を「確認済み」か「除外」に書き換える。手順は music/tools/README.md\n")
        writer = csv.DictWriter(f, fieldnames=CANDIDATE_COLUMNS, lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        for number, row in enumerate(rows, start=1):
            row = dict(row)
            row["id"] = f"c{number:04d}"  # 候補の番号（songs.csv の id は add_confirmed.py が付ける）
            writer.writerow(row)


def write_landmark_candidates(rows, place_info, coordinates, known_names, path=LANDMARK_CANDIDATES_PATH):
    """
    何をする関数か：候補曲に出てくる新しいゆかりの地を、緯度・経度・範囲つきで書き出す。
    引数：
        rows        … candidates.csv の行のリスト
        place_info  … {地名: {"page", "radius_km"}}
        coordinates … {記事名: (緯度, 経度)}
        known_names … landmarks.csv にすでにある地名
        path        … 書き出す場所
    戻り値：書き出した地名の数
    """
    used = set()
    for row in rows:
        used.update(name for name in row["places"].split("|") if name)
    count = 0
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write("# 担当：音楽×地図の接続　このファイルの役割：landmarks.csv に無いゆかりの地の候補。"
                "add_confirmed.py が、確認済みの曲で使われた地名だけを landmarks.csv に足す\n")
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["name", "lat", "lon", "radius_km", "source"])
        for name in sorted(used - set(known_names)):
            info = place_info.get(name, {"page": name, "radius_km": tag_rules.CITY_RADIUS_KM})
            if info["page"] not in coordinates:
                continue
            lat, lon = coordinates[info["page"]]
            writer.writerow([name, lat, lon, info["radius_km"], "Wikipedia:" + info["page"]])
            count += 1
    return count


def count_by(rows, column):
    """行を column の値ごとに数える。"""
    counts = {}
    for row in rows:
        counts[row[column]] = counts.get(row[column], 0) + 1
    return counts


def main(argv=None):
    parser = argparse.ArgumentParser(description="邦楽の候補曲とタグの下書きを集めて data/candidates.csv に書き出す")
    parser.add_argument("--check-limit", type=int, default=None, help="iTunes で実在を確かめる曲数の上限")
    parser.add_argument("--no-check", action="store_true", help="実在の確認をしない")
    args = parser.parse_args(argv)

    fetch = Fetcher()
    rules = recommender.load_rules()
    existing = {song_key(song["title"], song["artist"]) for song in recommender.load_songs()}
    known_places = landmarks.load_landmarks()

    wiki_songs, place_info = wikipedia.collect(fetch)
    kahi_texts = kahi.kahi_snippets(fetch)
    print(f"歌碑：「歌碑」と書かれた曲の記事 {len(kahi_texts)} 件を見つけました")
    key = lastfm.api_key()
    print("Last.fm：" + ("使います" if key else "環境変数 LASTFM_API_KEY が無いので使いません"))
    rows = build_candidates(wiki_songs, place_info, kahi_texts, rules, existing, key, fetch, list(known_places))
    rows = keep_human_edits(rows, CANDIDATES_PATH)

    if not args.no_check:
        print("iTunes で実在を確認します（1曲3秒。確認済みの曲はキャッシュを使います）")
        checked = check_existence(rows, fetch, limit=args.check_limit)
        print(f"  {checked} 曲を確認しました")

    write_candidates(rows)
    used_pages = [info["page"] for info in place_info.values()]
    coordinates = wikipedia.place_coordinates(sorted(set(used_pages)), fetch)
    new_places = write_landmark_candidates(rows, place_info, coordinates, known_places)

    print(f"\ncandidates.csv に {len(rows)} 曲を書き出しました：{CANDIDATES_PATH}")
    print("  信頼度：" + "、".join(f"{k} {v}" for k, v in sorted(count_by(rows, 'confidence').items())))
    print("  状態：" + "、".join(f"{k} {v}" for k, v in sorted(count_by(rows, 'status').items())))
    unchecked = sum(1 for row in rows if row["status"] == UNCHECKED and not row.get("apple_music"))
    if unchecked:
        print(f"  まだ実在を確認していない曲 {unchecked} 曲（もう一度実行すると続きから確認します）")
    print(f"landmark_candidates.csv に新しいゆかりの地 {new_places} か所を書き出しました")
    print(f"ネットに問い合わせた回数：{fetch.network_calls}")


if __name__ == "__main__":
    main()
