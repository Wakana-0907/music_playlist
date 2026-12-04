"""画面。地図と、押した場所の名前だけ。下のタブはまだない。"""

from __future__ import annotations

import html

import streamlit as st

from map import label_map
from songs_view import show_songs

DEFAULT_CENTER = (35.665, 139.795)
DEFAULT_ZOOM = 15.0

_CLASS_DETAIL = {
    "park": "公園",
    "garden": "庭園",
    "playground": "公園",
    "peak": "山",
    "volcano": "山",
    "beach": "海",
    "sea": "海",
    "ocean": "海",
    "water": "水辺",
    "river": "川",
    "canal": "川",
    "place_of_worship": "寺社",
    "museum": "博物館",
    "attraction": "観光",
    "viewpoint": "展望",
    "zoo": "動物園",
    "aquarium": "水族館",
    "castle": "城",
}


def main() -> None:
    st.set_page_config(page_title="musiz-map", layout="centered", initial_sidebar_state="collapsed")
    _styles()
    st.markdown("<div class='topbar'><p class='mark'>musiz-map</p></div>", unsafe_allow_html=True)
    _map_page()


def _styles() -> None:
    st.markdown(
        """
        <style>
        html, body, .stApp {
            font-family: "Hiragino Sans", "Hiragino Kaku Gothic ProN", "Avenir Next", "Segoe UI", sans-serif;
            background: linear-gradient(180deg, #c5e4f7 0px, #f4f8fc 240px, #f4f8fc 100%);
            color: #1c2833;
        }
        header[data-testid="stHeader"], footer, [data-testid="stToolbar"], #MainMenu { display: none !important; }
        .block-container { max-width: 760px; padding-top: 1.2rem; }
        .stMarkdown .mark { margin: 0 0 0.8rem; color: #1b7fbf; font-size: 1.15rem; font-weight: 700; }
        .stMarkdown .section-title { margin: 0 0 0.6rem; color: #16324a; font-size: 1.2rem; font-weight: 700; }
        iframe { border: 1px solid #e3ebf3; border-radius: 24px; }
        .stMarkdown .place-card {
            margin: 0.75rem 0 0.2rem; padding: 0.9rem 1rem; background: #ffffff;
            border-radius: 18px; box-shadow: 0 8px 24px rgba(22, 50, 74, 0.08);
        }
        .stMarkdown .place-name { margin: 0; color: #16324a; font-size: 1.15rem; font-weight: 700; }
        .stMarkdown .place-meta { margin: 0.25rem 0 0; color: #5c6b7a; font-size: 0.85rem; font-weight: 700; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _here() -> tuple[float, float] | None:
    try:
        lat = float(st.query_params.get("lat"))
        lon = float(st.query_params.get("lon"))
    except (TypeError, ValueError):
        return None
    if -90 <= lat <= 90 and -180 <= lon <= 180:
        return lat, lon
    return None


def _return_here(here: tuple[float, float]) -> None:
    st.session_state.map_center = here
    st.session_state.map_zoom = 16.0
    st.session_state.map_move = int(st.session_state.get("map_move") or 0) + 1


def _take_location_from_url(here: tuple[float, float] | None) -> None:
    if st.query_params.get("loc") == "denied":
        st.session_state.loc_denied = True
        st.query_params.pop("loc", None)
    if st.query_params.get("goto") == "1" and here:
        _return_here(here)
        st.query_params.pop("goto", None)


def _place_from_label(payload: dict | None) -> dict | None:
    if not isinstance(payload, dict):
        return None
    name = str(payload.get("name") or "").strip()
    try:
        lat = float(payload["lat"])
        lon = float(payload["lon"])
    except (KeyError, TypeError, ValueError):
        return None
    if not name or not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    kind = str(payload.get("subclass") or payload.get("kind") or "")
    detail = _CLASS_DETAIL.get(kind, "")
    place = {"name": name, "lat": lat, "lon": lon}
    if detail:
        place["detail"] = detail
    # 曲を選ぶときに場所の種類を使うので、地図の分類も残しておく
    place["kind"] = str(payload.get("kind") or "")
    place["subclass"] = str(payload.get("subclass") or "")
    place["layer"] = str(payload.get("layer") or "")
    return place


def _map_page() -> None:
    st.markdown("<p class='section-title'>マップ</p>", unsafe_allow_html=True)
    focus = st.session_state.get("map_search")
    here = _here()
    _take_location_from_url(here)
    center = st.session_state.get("map_center") or DEFAULT_CENTER
    zoom = int(st.session_state.get("map_zoom") or DEFAULT_ZOOM)
    st.caption("地図に書いてある名前を押すと、その場所が出ます。")
    pin = None
    if focus and focus.get("lat") is not None and focus.get("lon") is not None:
        pin = {"name": focus.get("name") or "", "lat": float(focus["lat"]), "lon": float(focus["lon"])}
    picked = label_map(
        lat=float(center[0]),
        lon=float(center[1]),
        zoom=zoom,
        move=int(st.session_state.get("map_move") or 0),
        pin=pin,
        here={"lat": here[0], "lon": here[1]} if here else None,
    )
    if isinstance(picked, dict) and picked.get("id") != st.session_state.get("label_click_id"):
        place = _place_from_label(picked)
        if place is not None:
            st.session_state.label_click_id = picked.get("id")
            st.session_state.map_search = place
            st.rerun()
    if here is not None:
        st.caption("青い点が現在地です。")
    elif st.session_state.get("loc_denied"):
        st.caption("位置情報をオンにすると、現在地が表示されます。右下のボタンをもう一度押してください。")
    if focus and focus.get("name"):
        _show_place(focus)


def _show_place(place) -> None:
    detail = str(place.get("detail") or "")
    st.markdown(
        "<div class='place-card'>"
        f"<p class='place-name'>{html.escape(str(place.get('name') or ''))}</p>"
        + (f"<p class='place-meta'>{html.escape(detail)}</p>" if detail else "")
        + "</div>",
        unsafe_allow_html=True,
    )
    show_songs(place)


if __name__ == "__main__":
    main()
