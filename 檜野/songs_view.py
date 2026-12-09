"""地図で押した場所のカードの下に、おすすめの曲を出す。

担当：音楽×地図の接続
曲を選ぶのは music/for_place.py の recommend_for_place()。このファイルは画面に並べるだけ。
app.py からは show_songs(place) を1回呼ぶ。

試しに別の日時で選びたいときは、URL の後ろに ?at=2026-08-15T17:00 のように付けて開く
（例：http://localhost:8501/?at=2026-08-15T17:00 で「8月15日の17時」として選ぶ）。
"""

from __future__ import annotations

import html
import sys
import zlib
from datetime import datetime
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

# リポジトリのフォルダ（檜野 の1つ上）を読み込み先に足して、music を import できるようにする
_ROOT = str(Path(__file__).resolve().parent.parent)
if _ROOT not in sys.path:
    sys.path.append(_ROOT)

from music.for_place import JAPAN, PlaceError, recommend_for_place  # noqa: E402


@st.cache_data(ttl=600, show_spinner=False)
def _recommend(name: str, lat: float, lon: float, kind: str, subclass: str, layer: str, at: str) -> dict:
    """同じ場所を何度も押したときに計算し直さないよう、10分間だけ結果を覚えておく。"""
    place = {"name": name, "lat": lat, "lon": lon, "kind": kind, "subclass": subclass, "layer": layer}
    return recommend_for_place(place, now=_parse_at(at))


def _parse_at(text: str) -> datetime | None:
    """URL の ?at=2026-08-15T17:00 を日時にする。無い・読めないときは None（＝今の日本時間）。"""
    if not text:
        return None
    try:
        return datetime.fromisoformat(text).replace(tzinfo=JAPAN)
    except ValueError:
        return None


def show_songs(place: dict) -> None:
    try:
        result = _recommend(
            str(place.get("name") or ""),
            float(place["lat"]),
            float(place["lon"]),
            str(place.get("map_kind") or ""),
            str(place.get("map_subclass") or ""),
            str(place.get("map_layer") or ""),
            str(st.query_params.get("at") or ""),
        )
    except (PlaceError, KeyError, TypeError, ValueError):
        st.caption("この場所では曲を選べませんでした。")
        return

    _styles()
    context = result["context"]
    moods = "".join(f"<span class='mood'>{html.escape(m['tag'])}</span>" for m in result["moods"])
    weather = context.get("weather") or "天気不明"
    sun = f"（日の入り {context['sunset']}）" if context.get("sunset") else ""
    st.markdown(
        "<p class='section-title songs-title'>この場所に合う曲</p>"
        f"<p class='songs-context'>{html.escape(context['place_type'])} ・ {html.escape(weather)} ・ "
        f"{html.escape(context['time_of_day'])}{html.escape(sun)} ・ {html.escape(context['season'])}（{context['month']}月{context['day']}日）</p>"
        f"<div class='moods'>{moods}</div>",
        unsafe_allow_html=True,
    )

    if not result["songs"]:
        st.caption("合う曲が見つかりませんでした。")
        return

    # app.py の「iframe を画面いっぱいの高さにする」指定が再生プレイヤーに効かないよう、
    # 曲の一覧を songs という名前の入れ物に入れ、_styles() で高さを指定し直す
    with st.container(key="songs"):
        for song in result["songs"]:
            _show_song(song)


def _show_song(song: dict) -> None:
    links = ""
    for link in song["links"]:
        label = link["label"] if link["direct"] else link["label"] + " で探す"
        css = "app-link" if link["direct"] else "app-link search"
        links += f"<a class='{css}' href='{html.escape(link['url'])}' target='_blank' rel='noopener'>{html.escape(label)}</a>"

    st.markdown(
        "<div class='song-card'>"
        f"<p class='song-title'>{html.escape(song['title'])}</p>"
        f"<p class='song-artist'>{html.escape(song['artist'])}</p>"
        f"<p class='song-reason'>{html.escape(song['reason'])}</p>"
        f"<div class='app-links'>{links}</div>"
        "</div>",
        unsafe_allow_html=True,
    )
    _show_player(song["players"])


def _show_player(players: dict) -> None:
    """画面の中で聴けるものがあれば1つだけ出す。フルで聴ける YouTube → Spotify → Apple Music の試聴 の順。"""
    if players.get("youtube_embed"):
        with st.container(key=_player_key("youtube", players["youtube_embed"])):
            components.iframe(players["youtube_embed"], height=200)
    elif players.get("spotify_embed"):
        with st.container(key=_player_key("spotify", players["spotify_embed"])):
            components.iframe(players["spotify_embed"], height=80)
    elif players.get("apple_preview"):
        st.audio(players["apple_preview"])


def _player_key(kind: str, url: str) -> str:
    """プレイヤーの入れ物の名前。CSS で種類ごとに高さを変えるため、名前の先頭を player_youtube / player_spotify にする。"""
    return f"player_{kind}_{zlib.crc32(url.encode())}"


def _styles() -> None:
    st.markdown(
        """
        <style>
        .stMarkdown .songs-title { margin-top: 1.4rem; }
        .stMarkdown .songs-context { margin: -0.3rem 0 0.4rem; color: #5c6b7a; font-size: 0.85rem; font-weight: 700; }
        .stMarkdown .moods { margin: 0 0 0.4rem; }
        .stMarkdown .mood {
            display: inline-block; margin: 0 0.35rem 0.3rem 0; padding: 0.15rem 0.7rem;
            background: #e3f1fb; color: #1b7fbf; border-radius: 999px; font-size: 0.8rem; font-weight: 700;
        }
        .stMarkdown .song-card {
            margin: 0.6rem 0 0.2rem; padding: 0.85rem 1rem; background: #ffffff;
            border-radius: 18px; box-shadow: 0 8px 24px rgba(22, 50, 74, 0.08);
        }
        .stMarkdown .song-title { margin: 0; color: #16324a; font-size: 1.05rem; font-weight: 700; }
        .stMarkdown .song-artist { margin: 0.1rem 0 0; color: #5c6b7a; font-size: 0.85rem; }
        .stMarkdown .song-reason { margin: 0.4rem 0 0; color: #1c2833; font-size: 0.85rem; }
        .stMarkdown .app-links { margin-top: 0.6rem; }
        .stMarkdown .app-link {
            display: inline-block; margin: 0 0.4rem 0.3rem 0; padding: 0.25rem 0.75rem;
            border: 1px solid #1b7fbf; background: #1b7fbf; color: #ffffff !important;
            border-radius: 999px; font-size: 0.8rem; font-weight: 700; text-decoration: none;
        }
        .stMarkdown .app-link.search { background: #ffffff; color: #1b7fbf !important; }
        .st-key-songs [class*="st-key-player_youtube"] iframe { height: 200px !important; min-height: 0; border-radius: 12px; }
        .st-key-songs [class*="st-key-player_spotify"] iframe { height: 80px !important; min-height: 0; border-radius: 12px; }
        </style>
        """,
        unsafe_allow_html=True,
    )
