import hashlib
import json
import os
import sqlite3
import subprocess
import sys

# --- 右上の▶ボタンで直接Streamlitを起動する処理 ---
if __name__ == "__main__":
    if os.environ.get("STREAMLIT_RUNNING") != "1":
        env = os.environ.copy()
        env["STREAMLIT_RUNNING"] = "1"
        # streamlitが入っている方のPythonを直接指定して起動する
        python_path = "/Users/uchidamao/.venv/bin/python3.12"
        subprocess.run([python_path, "-m", "streamlit", "run", __file__], env=env)
        sys.exit()

import streamlit as st

# --- ページ設定 ---
st.set_page_config(page_title="Music App", page_icon="🎵", layout="centered")
DB_NAME = "music_app.db"


# --- データベース初期化 ---
def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY,
            password TEXT NOT NULL,
            email TEXT,
            gender TEXT,
            age_group TEXT,
            genres TEXT
        )
    """)
    conn.commit()
    conn.close()


init_db()


# --- DB操作関数 ---
def make_hashes(password):
    return hashlib.sha256(str.encode(password)).hexdigest()


def create_user(username, password):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    try:
        c.execute(
            "INSERT INTO users (username, password) VALUES (?, ?)",
            (username, make_hashes(password)),
        )
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False  # ユーザー名重複
    finally:
        conn.close()


def verify_user(username, password):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT password FROM users WHERE username = ?", (username,))
    row = c.fetchone()
    conn.close()
    if row and row[0] == make_hashes(password):
        return True
    return False


def get_user_profile(username):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute(
        "SELECT email, gender, age_group, genres FROM users WHERE username = ?",
        (username,),
    )
    row = c.fetchone()
    conn.close()
    if row and row[0] is not None:
        return {
            "email": row[0],
            "gender": row[1],
            "age_group": row[2],
            "genres": json.loads(row[3]),
        }
    return None


def update_user_profile(username, email, gender, age_group, genres):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute(
        """
        UPDATE users
        SET email = ?, gender = ?, age_group = ?, genres = ?
        WHERE username = ?
        """,
        (email, gender, age_group, json.dumps(genres, ensure_ascii=False), username),
    )
    conn.commit()
    conn.close()


# --- セッション管理 ---
if "logged_in_user" not in st.session_state:
    st.session_state.logged_in_user = None


# --- 画面1: ログイン・アカウント作成 ---
def auth_screen():
    st.title("🎵 Music App へようこそ")
    tab1, tab2 = st.tabs(["ログイン", "新規アカウント作成"])

    with tab1:
        with st.form("login_form"):
            username = st.text_input("ユーザーID")
            password = st.text_input("パスワード", type="password")
            if st.form_submit_button("ログイン"):
                if verify_user(username, password):
                    st.session_state.logged_in_user = username
                    st.rerun()
                else:
                    st.error("ユーザーIDまたはパスワードが間違っています。")

    with tab2:
        with st.form("signup_form"):
            new_user = st.text_input("新しいユーザーID")
            new_pass = st.text_input("新しいパスワード", type="password")
            confirm_pass = st.text_input("パスワード（確認）", type="password")
            if st.form_submit_button("アカウント作成"):
                if not new_user or not new_pass:
                    st.warning("IDとパスワードを入力してください。")
                elif new_pass != confirm_pass:
                    st.error("パスワードが一致しません。")
                elif create_user(new_user, new_pass):
                    st.success(
                        "アカウントを作成しました！「ログイン」タブからログインしてください。"
                    )
                else:
                    st.error("そのユーザーIDは既に使われています。")


# --- 画面2: プロフィール設定（初回ログイン時） ---
def onboarding_screen():
    user = st.session_state.logged_in_user
    st.title("🎧 プロフィール設定")
    st.write(
        f"ようこそ **{user}** さん！あなたに合った音楽を提案するために教えてください。"
    )

    with st.form("profile_form"):
        email = st.text_input("メールアドレス", placeholder="example@mail.com")

        col1, col2 = st.columns(2)
        with col1:
            gender = st.selectbox(
                "性別", ["選択してください", "男性", "女性", "その他", "回答しない"]
            )
        with col2:
            age_group = st.selectbox(
                "年代",
                [
                    "選択してください",
                    "10代",
                    "20代",
                    "30代",
                    "40代",
                    "50代",
                    "60代以上",
                ],
            )

        genres = st.multiselect(
            "好きな音楽ジャンル（複数選択可）",
            [
                "J-POP",
                "ロック",
                "ヒップホップ / R&B",
                "EDM / エレクトロ",
                "ジャズ",
                "クラシック",
                "アニソン / ボカロ",
                "K-POP",
                "洋楽ポップス",
            ],
        )

        if st.form_submit_button("登録してアプリを始める"):
            if not email or "@" not in email:
                st.warning("正しいメールアドレスを入力してください。")
            elif gender == "選択してください" or age_group == "選択してください":
                st.warning("性別と年代を選択してください。")
            elif not genres:
                st.warning("好きなジャンルを1つ以上選んでください。")
            else:
                update_user_profile(user, email, gender, age_group, genres)
                st.rerun()


# --- 画面3: メイン画面 ---
def main_app_screen(profile):
    user = st.session_state.logged_in_user

    with st.sidebar:
        st.write(f"ログイン中: **{user}**")
        st.write(f"年代・性別: {profile['age_group']} / {profile['gender']}")
        st.write("好きなジャンル:")
        for g in profile["genres"]:
            st.markdown(f"- 🎵 {g}")
        if st.button("ログアウト"):
            st.session_state.logged_in_user = None
            st.rerun()

    st.title("🎶 あなたへのおすすめ音楽")
    st.write(
        f"**{', '.join(profile['genres'])}** が好きな **{user}** さん向けの画面です。"
    )


# --- ルーティング ---
if st.session_state.logged_in_user is None:
    auth_screen()
else:
    profile = get_user_profile(st.session_state.logged_in_user)
    if profile is None:
        onboarding_screen()
    else:
        main_app_screen(profile)