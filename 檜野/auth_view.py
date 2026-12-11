"""ログイン・アカウント作成・プロフィール登録の画面。画面の作りと文言は、内田さんのブランチの app.py のまま。
アカウントの保存そのものは music/accounts.py。"""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

_ROOT = str(Path(__file__).resolve().parent.parent)
if _ROOT not in sys.path:
    sys.path.append(_ROOT)

from music import accounts  # noqa: E402


def show_login() -> None:
    """ログイン前の画面。ログインに成功すると st.session_state.user にユーザーIDを入れる。"""
    st.title("🎵 Music App へようこそ")
    tab1, tab2 = st.tabs(["ログイン", "新規アカウント作成"])

    with tab1:
        with st.form("login_form"):
            username = st.text_input("ユーザーID")
            password = st.text_input("パスワード", type="password")
            if st.form_submit_button("ログイン"):
                if accounts.verify_user(username, password):
                    st.session_state.user = username.strip()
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
                elif accounts.create_user(new_user, new_pass):
                    st.success("アカウントを作成しました！「ログイン」タブからログインしてください。")
                else:
                    st.error("そのユーザーIDは既に使われています。")


def show_profile_form(username: str) -> None:
    """初めてログインしたときのプロフィール登録。好きなジャンルは、曲を選ぶときに使う。"""
    choose = "選択してください"
    st.title("🎧 プロフィール設定")
    st.write(f"ようこそ **{username}** さん！あなたに合った音楽を提案するために教えてください。")

    with st.form("profile_form"):
        email = st.text_input("メールアドレス", placeholder="example@mail.com")

        col1, col2 = st.columns(2)
        with col1:
            gender = st.selectbox("性別", [choose] + accounts.GENDERS)
        with col2:
            age_group = st.selectbox("年代", [choose] + accounts.AGE_GROUPS)

        genres = st.multiselect("好きな音楽ジャンル（複数選択可）", accounts.GENRES)

        if st.form_submit_button("登録してアプリを始める"):
            if not email or "@" not in email:
                st.warning("正しいメールアドレスを入力してください。")
            elif gender == choose or age_group == choose:
                st.warning("性別と年代を選択してください。")
            elif not genres:
                st.warning("好きなジャンルを1つ以上選んでください。")
            else:
                accounts.save_profile(username, email, gender, age_group, genres)
                st.rerun()
