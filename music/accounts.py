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
