# このファイルの役割：ログイン用のアカウントを保存する（SQLite）。画面（Streamlit）には依存しないので、単体でテストできる。
#   保存先は、リポジトリ直下の .data/music_app.db（Git には載せない。.gitignore に書いてある）。
#   パスワードはそのまま保存せず、ユーザーごとのランダムな値（salt）を混ぜてから pbkdf2 で変換した値を保存する。
#   原型：内田さんのブランチの app.py（ユーザー名・パスワード・メール・性別・年代・好きなジャンル）

import hashlib
import hmac
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path

DEFAULT_DB = Path(__file__).resolve().parent.parent / ".data" / "music_app.db"

# 登録画面で選べるジャンル。songs.csv の genres 列も、この名前に合わせる
GENRES = [
    "J-POP", "ロック", "ヒップホップ / R&B", "EDM / エレクトロ", "ジャズ",
    "クラシック", "アニソン / ボカロ", "K-POP", "洋楽ポップス",
]
GENDERS = ["男性", "女性", "その他", "回答しない"]
AGE_GROUPS = ["10代", "20代", "30代", "40代", "50代", "60代以上"]

_ITERATIONS = 200_000


def _connect(path=None):
    path = Path(path or DEFAULT_DB)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY,
            password TEXT NOT NULL,
            email TEXT,
            gender TEXT,
            age_group TEXT,
            genres TEXT
        )
        """
    )
    # 👍(1)/👎(-1)。1人1曲につき1つ。みんなのランキングにも使う
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS likes (
            username TEXT NOT NULL,
            song_id TEXT NOT NULL,
            value INTEGER NOT NULL,
            PRIMARY KEY (username, song_id)
        )
        """
    )
    # 自分で立てたピン。曲は、曲一覧から選んだもの（song_id あり）か、自分で入力したもの（song_id は空）
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS pins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            name TEXT NOT NULL,
            lat REAL NOT NULL,
            lon REAL NOT NULL,
            song_id TEXT NOT NULL DEFAULT '',
            title TEXT NOT NULL DEFAULT '',
            artist TEXT NOT NULL DEFAULT ''
        )
        """
    )
    return conn


def _hash(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _ITERATIONS).hex()


def create_user(username, password, path=None):
    """アカウントを作る。同じユーザーIDがすでにあるとき（や、空のとき）は False。"""
    username = (username or "").strip()
    if not username or not password:
        return False
    salt = os.urandom(16)
    stored = "pbkdf2$" + salt.hex() + "$" + _hash(password, salt)
    with closing(_connect(path)) as conn:
        try:
            conn.execute("INSERT INTO users (username, password) VALUES (?, ?)", (username, stored))
            conn.commit()
        except sqlite3.IntegrityError:
            return False
    return True


def verify_user(username, password, path=None):
    """ユーザーIDとパスワードが合っていれば True。"""
    with closing(_connect(path)) as conn:
        row = conn.execute("SELECT password FROM users WHERE username = ?", ((username or "").strip(),)).fetchone()
    if not row:
        return False
    try:
        _, salt_hex, expected = row[0].split("$")
        actual = _hash(password or "", bytes.fromhex(salt_hex))
    except ValueError:
        return False
    return hmac.compare_digest(actual, expected)


def get_profile(username, path=None):
    """登録済みのプロフィール {"email", "gender", "age_group", "genres"}。まだ登録していなければ None。"""
    with closing(_connect(path)) as conn:
        row = conn.execute(
            "SELECT email, gender, age_group, genres FROM users WHERE username = ?", (username,)
        ).fetchone()
    if not row or row[0] is None:
        return None
    return {"email": row[0], "gender": row[1], "age_group": row[2], "genres": json.loads(row[3] or "[]")}


def save_profile(username, email, gender, age_group, genres, path=None):
    """プロフィール（メール・性別・年代・好きなジャンル）を保存する。"""
    with closing(_connect(path)) as conn:
        conn.execute(
            "UPDATE users SET email = ?, gender = ?, age_group = ?, genres = ? WHERE username = ?",
            (email, gender, age_group, json.dumps(list(genres), ensure_ascii=False), username),
        )
        conn.commit()


def add_pin(username, name, lat, lon, song_id="", title="", artist="", path=None):
    """自分のピンを1つ保存して、そのピンの番号（id）を返す。"""
    with closing(_connect(path)) as conn:
        cursor = conn.execute(
            "INSERT INTO pins (username, name, lat, lon, song_id, title, artist) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (username, (name or "").strip() or "マイピン", float(lat), float(lon), song_id or "", title or "", artist or ""),
        )
        conn.commit()
        return cursor.lastrowid


def list_pins(username, path=None):
    """その人のピンの一覧（新しいものが先）。"""
    with closing(_connect(path)) as conn:
        rows = conn.execute(
            "SELECT id, name, lat, lon, song_id, title, artist FROM pins WHERE username = ? ORDER BY id DESC", (username,)
        ).fetchall()
    keys = ["id", "name", "lat", "lon", "song_id", "title", "artist"]
    return [dict(zip(keys, row)) for row in rows]


def get_pin(username, pin_id, path=None):
    """ピンを1つ返す。無い・他の人のピンなら None。"""
    for pin in list_pins(username, path):
        if pin["id"] == pin_id:
            return pin
    return None


def delete_pin(username, pin_id, path=None):
    """自分のピンを消す。消せたら True。"""
    with closing(_connect(path)) as conn:
        cursor = conn.execute("DELETE FROM pins WHERE id = ? AND username = ?", (pin_id, username))
        conn.commit()
        return cursor.rowcount > 0


def set_like(username, song_id, value, path=None):
    """曲への評価を保存する。value は 1（好き）・-1（合わない）・0（取り消し）。"""
    with closing(_connect(path)) as conn:
        if value == 0:
            conn.execute("DELETE FROM likes WHERE username = ? AND song_id = ?", (username, song_id))
        else:
            conn.execute(
                "INSERT INTO likes (username, song_id, value) VALUES (?, ?, ?) "
                "ON CONFLICT(username, song_id) DO UPDATE SET value = excluded.value",
                (username, song_id, 1 if value > 0 else -1),
            )
        conn.commit()


def get_likes(username, path=None):
    """その人の評価 {song_id: 1 or -1}。"""
    with closing(_connect(path)) as conn:
        rows = conn.execute("SELECT song_id, value FROM likes WHERE username = ?", (username,)).fetchall()
    return {song_id: value for song_id, value in rows}


def ranking(limit=10, path=None):
    """みんなのランキング。「好き」と言った人 + ピンに付けた人（同じ人は1曲1回まで）の数が多い順。

    返すのは [{"song_id", "likes", "pins", "score"}]。同点は song_id 順。
    """
    with closing(_connect(path)) as conn:
        like_rows = conn.execute("SELECT song_id, COUNT(*) FROM likes WHERE value = 1 GROUP BY song_id").fetchall()
        pin_rows = conn.execute(
            "SELECT song_id, COUNT(DISTINCT username) FROM pins WHERE song_id != '' GROUP BY song_id"
        ).fetchall()
    counts = {}
    for song_id, n in like_rows:
        counts.setdefault(song_id, {"likes": 0, "pins": 0})["likes"] = n
    for song_id, n in pin_rows:
        counts.setdefault(song_id, {"likes": 0, "pins": 0})["pins"] = n
    items = [
        {"song_id": song_id, **c, "score": c["likes"] + c["pins"]} for song_id, c in counts.items()
    ]
    items.sort(key=lambda item: (-item["score"], item["song_id"]))
    return items[:limit]
