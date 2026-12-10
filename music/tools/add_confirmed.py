# 担当：音楽×地図の接続
# このファイルの役割：data/candidates.csv のうち、人が status を「確認済み」にした行だけを data/songs.csv に追加する。
#   - id は songs.csv の続き番号（s053, s054, …）
#   - songs.csv にすでにある曲（曲名とアーティスト名が同じ）は追加しない
#   - 値の書き間違い（決まっていないムード・時間帯など）がある行は追加せず、理由を表示する
#   - 新しいゆかりの地は data/landmark_candidates.csv から data/landmarks.csv に足す
#
# 使い方：リポジトリのフォルダ（music_playlist）で
#     python -m music.tools.add_confirmed --dry-run   … 何が追加されるかだけ表示する（ファイルは変えない）
#     python -m music.tools.add_confirmed             … 追加する
#   追加したら python -m music.fill_links（Apple Music のリンク）と pytest music を実行する。

import argparse
import csv
import os
import re

from music import landmarks, recommender
from music.tools import tag_rules
from music.tools.collect_candidates import (
    CANDIDATES_PATH, CONFIRMED, LANDMARK_CANDIDATES_PATH, read_csv, song_key,
)

SONG_COLUMNS = ["id", "title", "artist", "youtube_id"] + tag_rules.TAG_COLUMNS
SEASON_NAMES = {"春", "夏", "秋", "冬"}


def valid_season(value):
    """seasons の1つの値が正しいか（季節名・1〜12の月・12/24 のような日付）。"""
    if value in SEASON_NAMES:
        return True
    match = re.fullmatch(r"(\d{1,2})(?:/(\d{1,2}))?", value)
    if not match:
        return False
    month = int(match.group(1))
    day = int(match.group(2) or 1)
    return 1 <= month <= 12 and 1 <= day <= 31


def problems(row, place_names):
    """
    何をする関数か：1行の値に間違いがないか調べる。
    引数：row … candidates.csv の1行、place_names … 使ってよい地名（landmarks.csv と landmark_candidates.csv）
    戻り値：間違いの説明のリスト（無ければ空）
    """
    found = []
    if not row.get("title", "").strip() or not row.get("artist", "").strip():
        found.append("曲名かアーティスト名が空です")
    moods = [v for v in row.get("moods", "").split("|") if v]
    if not 1 <= len(moods) <= 3:
        found.append("moods は1〜3個にしてください")
    for column, allowed in tag_rules.ALLOWED.items():
        for value in (v for v in row.get(column, "").split("|") if v):
            if value not in allowed:
                found.append(f"{column} の「{value}」は使えません（使えるのは {'・'.join(allowed)}）")
    for value in (v for v in row.get("seasons", "").split("|") if v):
        if not valid_season(value):
            found.append(f"seasons の「{value}」は使えません（春・夏・秋・冬、1〜12 の月、12/24 のような日付）")
    for value in (v for v in row.get("places", "").split("|") if v):
        if value not in place_names:
            found.append(f"places の「{value}」は landmarks.csv にも landmark_candidates.csv にもありません")
    return found


def next_number(songs):
    """songs.csv の id（s001 など）の一番大きい番号の次を返す。"""
    numbers = [int(song["id"][1:]) for song in songs if re.fullmatch(r"s\d+", song["id"])]
    return max(numbers, default=0) + 1


def append_rows(path, rows, columns):
    """
    何をする関数か：CSV の最後に行を足す（コメント行や既存の行はそのまま）。
    引数：path … ファイルの場所、rows … 足す行（辞書）のリスト、columns … 列の順番
    戻り値：なし
    """
    with open(path, encoding="utf-8") as f:
        ends_with_newline = f.read().endswith("\n")
    with open(path, "a", encoding="utf-8", newline="") as f:
        if not ends_with_newline:
            f.write("\n")
        writer = csv.DictWriter(f, fieldnames=columns, lineterminator="\n", extrasaction="ignore")
        writer.writerows(rows)


def add_confirmed(candidates_path=CANDIDATES_PATH, songs_path=recommender.SONGS_PATH,
                  landmarks_path=landmarks.LANDMARKS_PATH, landmark_candidates_path=LANDMARK_CANDIDATES_PATH,
                  dry_run=False, log=print):
    """
    何をする関数か：確認済みの候補を songs.csv に、必要なゆかりの地を landmarks.csv に追加する。
    引数：
        各 path … ファイルの場所（テストのときだけ変える）
        dry_run … True なら表示だけして、ファイルは変えない
        log     … 結果を表示する関数
    戻り値：{"added": 追加した曲数, "duplicates": 重複で外した数, "invalid": 間違いで外した数, "places": 足した地名の数}
    """
    songs = recommender.load_songs(songs_path)
    existing = {song_key(song["title"], song["artist"]) for song in songs}
    known_places = landmarks.load_landmarks(landmarks_path)
    place_candidates = {}
    if os.path.exists(landmark_candidates_path):
        place_candidates = {row["name"]: row for row in read_csv(landmark_candidates_path)}

    result = {"added": 0, "duplicates": 0, "invalid": 0, "places": 0}
    new_rows = []
    needed_places = []
    number = next_number(songs)
    for row in read_csv(candidates_path):
        if row.get("status") != CONFIRMED:
            continue
        key = song_key(row["title"], row["artist"])
        if key in existing:
            result["duplicates"] += 1
            continue
        errors = problems(row, set(known_places) | set(place_candidates))
        if errors:
            result["invalid"] += 1
            log(f"追加しません：{row['title']}／{row['artist']}（{'、'.join(errors)}）")
            continue
        existing.add(key)
        song = {column: row.get(column, "").strip() for column in SONG_COLUMNS}
        song["id"] = f"s{number:03d}"
        number += 1
        new_rows.append(song)
        for name in (v for v in song["places"].split("|") if v):
            if name not in known_places and name not in needed_places:
                needed_places.append(name)

    for song in new_rows:
        log(f"追加：{song['id']} {song['title']}／{song['artist']}")
    for name in needed_places:
        log(f"ゆかりの地を追加：{name}")
    result["added"] = len(new_rows)
    result["places"] = len(needed_places)
    if dry_run or not new_rows:
        return result

    append_rows(songs_path, new_rows, SONG_COLUMNS)
    if needed_places:
        append_rows(landmarks_path, [place_candidates[name] for name in needed_places], ["name", "lat", "lon", "radius_km"])
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description="candidates.csv の確認済みの行を songs.csv に追加する")
    parser.add_argument("--dry-run", action="store_true", help="表示だけして、ファイルは変えない")
    args = parser.parse_args(argv)
    result = add_confirmed(dry_run=args.dry_run)
    print(f"\n追加 {result['added']} 曲、重複で除外 {result['duplicates']} 曲、間違いで除外 {result['invalid']} 曲、"
          f"ゆかりの地の追加 {result['places']} か所" + ("（--dry-run なのでファイルは変えていません）" if args.dry_run else ""))
    if result["added"] and not args.dry_run:
        print("次に python -m music.fill_links と pytest music を実行してください")


if __name__ == "__main__":
    main()
