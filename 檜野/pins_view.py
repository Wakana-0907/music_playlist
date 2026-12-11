"""自分のピンを立てる画面。地図を押した場所に、曲を付けて保存する。保存先は music/accounts.py（ログインした人ごと）。"""
from __future__ import annotations

import streamlit as st

from music import accounts
from songs_view import catalog_options

OWN = "一覧にない曲を自分で入力する"


def show_new_pin_form(user: str) -> dict | None:
    """押した場所（st.session_state.new_pin）にピンを立てる入力欄。保存したら、そのピンを返す。"""
    spot = st.session_state.get("new_pin")
    if not spot:
        return None

    with st.container(key="newpin"):
        st.markdown("<p class='conditions-title'>新しいピン</p>", unsafe_allow_html=True)
        st.caption(f"地図で押した場所（緯度 {spot['lat']:.4f}・経度 {spot['lon']:.4f}）に立てます。")
        name = st.text_input("ピンの名前", placeholder="例：江ノ島の海", key="newpin_name")
        options = catalog_options()
        picked = st.selectbox("曲を選ぶ（文字を打つと探せます）", list(options), index=None, placeholder="曲名・アーティスト", key="newpin_song")
        own = st.checkbox(OWN, key="newpin_own")
        title = artist = ""
        if own:
            title = st.text_input("曲名", key="newpin_title").strip()
            artist = st.text_input("アーティスト", key="newpin_artist").strip()

        save, cancel = st.columns(2)
        with save:
            pressed = st.button("ピンを保存", key="newpin_save", width="stretch")
        with cancel:
            if st.button("やめる", key="newpin_cancel", width="stretch"):
                _clear()
                st.rerun()

    if not pressed:
        return None
    if own:
        if not title:
            st.warning("曲名を入力してください。")
            return None
        song_id = ""
    elif picked:
        song = options[picked]
        song_id, title, artist = song["id"], song["title"], song["artist"]
    else:
        st.warning("曲を選ぶか、自分で入力してください。")
        return None

    pin_id = accounts.add_pin(user, name, spot["lat"], spot["lon"], song_id, title, artist)
    _clear()
    return accounts.get_pin(user, pin_id)


def _clear() -> None:
    st.session_state.new_pin = None
    st.session_state.drop_off = True      # 「ピンを立てる」のスイッチは、次の画面で切る（今の画面では変えられないため）
    for key in ("newpin_name", "newpin_song", "newpin_own", "newpin_title", "newpin_artist"):
        st.session_state.pop(key, None)
