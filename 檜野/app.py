"""画面。起動は streamlit run app.py。"""

from __future__ import annotations

import html
from typing import Any

import streamlit as st

from auth_view import show_login, show_profile_form
from map import label_map
from pins_view import show_new_pin_form
from music import accounts
from songs_view import show_conditions, show_pin_song, show_song_catalog, show_songs, show_weather_time_recommendations

DEFAULT_CENTER = (35.665, 139.795)
DEFAULT_ZOOM = 15.0

_CLASS_DETAIL = {
    "park": "公園",
    "garden": "庭園",
    "playground": "公園",
    "national_park": "公園",
    "nature_reserve": "自然",
    "protected_area": "自然",
    "peak": "山",
    "volcano": "山",
    "beach": "海",
    "sea": "海",
    "ocean": "海",
    "water": "水辺",
    "lake": "水辺",
    "river": "川",
    "stream": "川",
    "canal": "川",
    "dock": "海",
    "school": "学校",
    "university": "大学",
    "college": "大学",
    "kindergarten": "学校",
    "hospital": "病院",
    "place_of_worship": "寺社",
    "museum": "博物館",
    "gallery": "美術館",
    "attraction": "観光",
    "viewpoint": "展望",
    "zoo": "動物園",
    "aquarium": "水族館",
    "castle": "城",
    "station": "駅",
    "railway": "駅",
    "rail": "駅",
    "halt": "駅",
    "subway": "駅",
    "bus": "バス停",
    "cemetery": "墓地",
    "pitch": "運動場",
    "stadium": "競技場",
    "library": "図書館",
    "cafe": "カフェ",
    "restaurant": "レストラン",
}


def _label_detail(kind: str, subclass: str, layer: str, name: str) -> str:
    for key in (subclass, kind):
        if key in _CLASS_DETAIL:
            return _CLASS_DETAIL[key]
    if "park" in layer:
        return "公園"
    if "peak" in layer:
        return "山"
    if layer.startswith("water"):
        return "水辺"
    if layer.startswith("highway"):
        return "道"
    if "公園" in name:
        return "公園"
    if name.endswith(("神社", "寺", "宮")):
        return "寺社"
    if "庭園" in name or "植物園" in name:
        return "庭園"
    if name.endswith("山"):
        return "山"
    if any(word in name for word in ("海浜", "海岸", "ビーチ")):
        return "海"
    return ""


def _place_from_label(payload: dict[str, Any] | None) -> dict[str, Any] | None:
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
    place: dict[str, Any] = {"name": name, "lat": lat, "lon": lon}
    detail = _label_detail(
        str(payload.get("kind") or ""),
        str(payload.get("subclass") or ""),
        str(payload.get("layer") or ""),
        name,
    )
    if detail:
        place["detail"] = detail
    # 曲を選ぶときに場所の種類を使うので、地図の分類も残しておく（カードの表示には使わない）
    place["map_kind"] = str(payload.get("kind") or "")
    place["map_subclass"] = str(payload.get("subclass") or "")
    place["map_layer"] = str(payload.get("layer") or "")
    if place["map_kind"] == "landmark":
        try:
            count = int(payload.get("count") or 0)
        except (TypeError, ValueError):
            count = 0
        place["detail"] = f"ゆかりの地 · {count}曲" if count else "ゆかりの地"
    return place


def _place_from_my_pin(user: str, payload: dict[str, Any]) -> dict[str, Any] | None:
    """自分のピン（地図で押したもの・保存した直後のもの）を、場所のカードに出せる形にする。"""
    try:
        pin = accounts.get_pin(user, int(payload.get("subclass")))
    except (TypeError, ValueError):
        return None
    if pin is None:
        return None
    return {
        "name": pin["name"], "lat": pin["lat"], "lon": pin["lon"], "detail": "自分のピン",
        "map_kind": "", "map_subclass": "", "map_layer": "", "mine_id": pin["id"],
    }


def _same_place(left: dict[str, Any], right: dict[str, Any]) -> bool:
    try:
        return abs(float(left["lat"]) - float(right["lat"])) < 0.0001 and abs(float(left["lon"]) - float(right["lon"])) < 0.0001
    except (KeyError, TypeError, ValueError):
        return False


def _remember_place(places: list[dict[str, Any]], place: dict[str, Any]) -> list[dict[str, Any]]:
    favorite = False
    visits = 0
    kept = []
    for item in places:
        if _same_place(item, place):
            favorite = bool(item.get("favorite"))
            visits = int(item.get("visits") or 1)
            continue
        kept.append(item)
    kept.insert(0, {**place, "favorite": favorite or bool(place.get("favorite")), "visits": visits + 1})
    return kept[:20]


def main() -> None:
    st.set_page_config(page_title="music-map", layout="centered", initial_sidebar_state="collapsed")
    # ログイン・プロフィール登録の画面は、元の見た目のまま（アプリ用の色は、ログインしたあとに当てる）
    user = st.session_state.get("user")
    if not user:
        show_login()
        return
    profile = accounts.get_profile(user)
    if profile is None:
        show_profile_form(user)
        return
    _styles()
    # 曲を選ぶときに、好きなジャンルを加点する（songs_view.py が読む）
    st.session_state.profile_genres = profile["genres"]

    title, logout = st.columns([3, 2], vertical_alignment="center")
    with title:
        st.markdown("<div class='topbar'><p class='mark'>music-map</p></div>", unsafe_allow_html=True)
    with logout:
        if st.button("ログアウト", key="logout"):
            st.session_state.clear()
            st.rerun()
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
        .block-container { max-width: 760px; padding-top: 1.2rem; padding-bottom: 6.4rem; }
        .stMarkdown .mark { margin: 0 0 0.8rem; color: #1b7fbf; font-size: 1.15rem; font-weight: 700; }
        .stMarkdown .section-title { margin: 0 0 0.6rem; color: #16324a; font-size: 1.2rem; font-weight: 700; }
        iframe {
            border: 1px solid #e3ebf3; border-radius: 24px;
            height: calc(100vh - 11.5rem) !important;
            min-height: 280px;
        }
        .stMarkdown .map-legend { display: flex; flex-wrap: wrap; gap: 0.45rem 0.85rem; margin: 0.35rem 0 0.2rem; }
        .stMarkdown .map-legend span { color: #5c6b7a; font-size: 0.82rem; font-weight: 700; }
        .stMarkdown .map-dot {
            display: inline-block; width: 0.55rem; height: 0.55rem; border-radius: 999px;
            margin-right: 0.28rem; vertical-align: 1px;
        }
        [data-testid="stHorizontalBlock"]:has(.st-key-logout),
        [data-testid="stHorizontalBlock"]:has([class*="st-key-history_"]) { flex-wrap: nowrap !important; gap: 0.5rem !important; }
        [data-testid="stHorizontalBlock"]:has(.st-key-logout) [data-testid="stColumn"],
        [data-testid="stHorizontalBlock"]:has([class*="st-key-history_"]) [data-testid="stColumn"] { min-width: 0 !important; }
        .st-key-logout { display: flex; justify-content: flex-end; }
        .st-key-logout button {
            min-height: 0; padding: 0.1rem 0; background: transparent !important; color: #5c6b7a !important;
            border: 0; box-shadow: none; font-size: 0.8rem; white-space: nowrap;
        }
        .st-key-logout button:hover { color: #1b7fbf !important; background: transparent !important; }
        .stButton > button {
            border-radius: 12px; min-height: 2.6rem; font-weight: 700; border: 0;
            background: #1b3a5c; color: #ffffff;
        }
        .stMarkdown .place-card {
            margin: 0.75rem 0 0.2rem; padding: 0.9rem 1rem; background: #ffffff;
            border-radius: 18px; box-shadow: 0 8px 24px rgba(22, 50, 74, 0.08);
        }
        .stMarkdown .place-name { margin: 0; color: #16324a; font-size: 1.15rem; font-weight: 700; }
        .stMarkdown .place-meta { margin: 0.25rem 0 0; color: #5c6b7a; font-size: 0.85rem; font-weight: 700; }
        .stMarkdown .place-kicker { margin: 0.7rem 0 0; color: #1b7fbf; font-size: 0.75rem; font-weight: 700; }
        .stMarkdown .place-song { margin: 0.15rem 0 0; color: #16324a; font-weight: 700; }
        .st-key-dock {
            position: fixed;
            z-index: 1000;
            left: 0;
            right: 0;
            bottom: 0;
            width: min(760px, 100%);
            margin: 0 auto;
            background: rgba(255, 255, 255, 0.98);
            border-top: 1px solid #e6edf3;
            box-shadow: 0 -8px 24px rgba(22, 50, 74, 0.06);
            padding: 0.15rem 0.85rem calc(0.2rem + env(safe-area-inset-bottom));
        }
        .st-key-dock [data-testid="stHorizontalBlock"] {
            flex-wrap: nowrap !important;
            gap: 0.1rem !important;
        }
        .st-key-dock [data-testid="stColumn"] {
            flex: 1 1 0% !important;
            width: 0 !important;
            min-width: 0 !important;
        }
        .st-key-dock button {
            display: flex !important;
            flex-direction: column !important;
            align-items: center !important;
            justify-content: center !important;
            gap: 0.12rem;
            min-height: 3.35rem;
            padding: 0.28rem 0.15rem 0.32rem !important;
            border: 0 !important;
            border-radius: 14px !important;
            background: transparent !important;
            color: #8b98a5 !important;
            box-shadow: none !important;
        }
        .st-key-dock button p {
            margin: 0; font-size: 0.62rem; font-weight: 700; line-height: 1.15;
            white-space: normal; text-align: center;
        }
        .st-key-dock button::before {
            content: "";
            display: block;
            width: 1.45rem;
            height: 1.45rem;
            background: currentColor;
            -webkit-mask: var(--dock-icon) center / contain no-repeat;
            mask: var(--dock-icon) center / contain no-repeat;
        }
        .st-key-dock_search { --dock-icon: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Ccircle cx='10.5' cy='10.5' r='6.2' fill='none' stroke='black' stroke-width='2.4'/%3E%3Cpath d='M15.2 15.2L20 20' fill='none' stroke='black' stroke-width='2.4' stroke-linecap='round'/%3E%3C/svg%3E"); }
        .st-key-dock_history { --dock-icon: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Ccircle cx='12' cy='12' r='8' fill='none' stroke='black' stroke-width='2.4'/%3E%3Cpath d='M12 7.2V12l3.2 2' fill='none' stroke='black' stroke-width='2.4' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E"); }
        .st-key-dock_song { --dock-icon: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cpath d='M9 17.2V6.2l9-2v9.2' fill='none' stroke='black' stroke-width='2.4' stroke-linecap='round' stroke-linejoin='round'/%3E%3Ccircle cx='6.6' cy='17.2' r='2.5' fill='none' stroke='black' stroke-width='2.4'/%3E%3Ccircle cx='15.6' cy='15.2' r='2.5' fill='none' stroke='black' stroke-width='2.4'/%3E%3C/svg%3E"); }
        .st-key-dock_recommend { --dock-icon: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Ccircle cx='12' cy='12' r='3.4' fill='none' stroke='black' stroke-width='2.2'/%3E%3Cpath d='M12 2.8v2.2M12 19v2.2M2.8 12h2.2M19 12h2.2M5.4 5.4l1.6 1.6M17 17l1.6 1.6M18.6 5.4L17 7M7 17l-1.6 1.6' fill='none' stroke='black' stroke-width='2.2' stroke-linecap='round'/%3E%3C/svg%3E"); }
        .st-key-dock button[data-testid="stBaseButton-primary"],
        .st-key-dock button[data-testid="stBaseButton-primary"]:hover,
        .st-key-dock button[data-testid="stBaseButton-primary"]:focus {
            color: #1b7fbf !important;
            background: transparent !important;
        }
        .st-key-dock button:hover,
        .st-key-dock button:focus { color: #1b7fbf !important; background: transparent !important; }
        </style>
        """,
        unsafe_allow_html=True,
    )


@st.cache_data(ttl=600, show_spinner=False)
def _landmark_pins() -> list[dict[str, Any]]:
    """曲のゆかりの地を、地図のピンにする。場所は music/data/landmarks.csv、曲数は songs.csv の places 列から数える。"""
    try:
        from music.landmarks import load_landmarks
        from music.pins import build_pins
        from music.recommender import load_songs

        return build_pins(load_songs(), load_landmarks())
    except (OSError, ValueError, KeyError):
        # データが読めなくても、地図そのものは使えるようにする
        return []


def _places() -> list:
    places = st.session_state.get("map_history")
    return list(places) if isinstance(places, list) else []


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
    st.session_state.loc_denied = False


def _take_location_from_url(here: tuple[float, float] | None) -> None:
    if st.query_params.get("loc") == "denied":
        st.session_state.ask_here = False
        st.session_state.loc_denied = True
        st.query_params.pop("loc", None)
    if st.query_params.get("goto") == "1" and here:
        st.session_state.ask_here = False
        _return_here(here)
        st.query_params.pop("goto", None)


def _map_page() -> None:
    places = _places()
    focus = st.session_state.get("map_search")
    here = _here()
    _take_location_from_url(here)
    selected = _selected_tab()

    if selected == "search":
        user = st.session_state.get("user") or ""
        if st.session_state.pop("drop_off", False):
            st.session_state.drop_mode = False
        my_pins = accounts.list_pins(user)
        new_pin = st.session_state.get("new_pin")
        center = st.session_state.get("map_center") or DEFAULT_CENTER
        zoom = int(st.session_state.get("map_zoom") or DEFAULT_ZOOM)
        pin = None
        if new_pin:
            pin = {"name": "ここ", "lat": float(new_pin["lat"]), "lon": float(new_pin["lon"])}
        elif focus and focus.get("lat") is not None and focus.get("lon") is not None:
            pin = {"name": focus.get("name") or "", "lat": float(focus["lat"]), "lon": float(focus["lon"])}
        stars = [
            {"name": place.get("name") or "", "lat": float(place["lat"]), "lon": float(place["lon"])}
            for place in places
            if place.get("favorite")
        ]
        picked = label_map(
            lat=float(center[0]),
            lon=float(center[1]),
            zoom=zoom,
            move=int(st.session_state.get("map_move") or 0),
            pin=pin,
            favorites=stars,
            landmarks=_landmark_pins(),
            mine=[{"id": item["id"], "name": item["name"], "lat": item["lat"], "lon": item["lon"]} for item in my_pins],
            drop_mode=bool(st.session_state.get("drop_mode")),
            here={"lat": here[0], "lon": here[1]} if here else None,
        )
        if isinstance(picked, dict) and picked.get("id") != st.session_state.get("label_click_id") and picked.get("kind") == "drop":
            # 「ピンを立てる」がオンのとき、押した場所に新しいピンを立てる
            st.session_state.label_click_id = picked.get("id")
            st.session_state.new_pin = {"lat": float(picked["lat"]), "lon": float(picked["lon"])}
            st.rerun()
        elif isinstance(picked, dict) and picked.get("id") != st.session_state.get("label_click_id"):
            place = _place_from_my_pin(user, picked) if picked.get("kind") == "mine" else _place_from_label(picked)
            if place is not None:
                st.session_state.label_click_id = picked.get("id")
                history = _remember_place(places, place)
                st.session_state.map_history = history
                st.session_state.map_search = history[0]
                st.rerun()
        st.toggle("ピンを立てる（オンにして、地図を押した場所に立てます）", key="drop_mode")
        st.markdown(
            "<div class='map-legend'>"
            "<span><i class='map-dot' style='background:#16324a'></i>曲のゆかりの地（数字は曲の数）</span>"
            "<span><i class='map-dot' style='background:#2a9d8f'></i>自分のピン</span>"
            "<span><i class='map-dot' style='background:#d64545'></i>選んだ場所</span>"
            "<span><i class='map-dot' style='background:#1b7fbf'></i>お気に入り</span>"
            "</div>",
            unsafe_allow_html=True,
        )
        if here is None and st.session_state.get("loc_denied"):
            st.caption("位置情報をオンにすると、現在地が表示されます。右下のボタンをもう一度押してください。")
        saved = show_new_pin_form(user)
        if saved:
            place = _place_from_my_pin(user, {"subclass": str(saved["id"])})
            history = _remember_place(places, place)
            st.session_state.map_history = history
            st.session_state.map_search = history[0]
            st.rerun()
        show_conditions()
        if focus and focus.get("name"):
            _show_place(focus)
    elif selected == "history":
        _history_page(places)
    elif selected == "song":
        show_song_catalog()
    else:
        st.markdown("<p class='section-title'>天気・時間別のおすすめ</p>", unsafe_allow_html=True)
        if focus and focus.get("name"):
            _show_place(focus, include_songs=False)
            show_weather_time_recommendations(focus)
        else:
            st.caption("場所を選ぶと、天気と時間帯に合わせた曲を見比べられます。")
            if st.button("地図で場所を選ぶ", key="recommend_choose_place"):
                st.session_state.bottom_tab = "search"
                st.rerun()

    _bottom_nav(selected)


def _history_page(places: list[dict[str, Any]]) -> None:
    st.markdown("<p class='section-title'>履歴・お気に入り</p>", unsafe_allow_html=True)
    if not places:
        st.caption("地図で場所を選ぶと、ここに履歴が表示されます。")
        return

    for index, place in enumerate(places):
        columns = st.columns([3, 1])
        with columns[0]:
            visits = int(place.get("visits") or 0)
            if st.button(
                str(place.get("name") or "名前のない場所") + (f"  ·  {visits}回" if visits else ""),
                key=f"history_place_{index}",
                width="stretch",
            ):
                st.session_state.map_search = place
                st.session_state.map_center = (float(place["lat"]), float(place["lon"]))
                st.session_state.bottom_tab = "recommend"
                st.rerun()
        with columns[1]:
            favorite = bool(place.get("favorite"))
            if st.button(
                "★" if favorite else "☆",
                key=f"history_favorite_{index}",
                help="お気に入りを解除" if favorite else "お気に入りに追加",
                width="stretch",
            ):
                updated = list(places)
                updated[index] = {**place, "favorite": not favorite}
                st.session_state.map_history = updated
                st.rerun()


def _selected_tab() -> str:
    tab = st.session_state.get("bottom_tab") or "search"
    if tab not in {"search", "history", "song", "recommend"}:
        return "search"
    return tab


def _bottom_nav(selected: str) -> None:
    items = (
        ("search", "検索"),
        ("history", "履歴"),
        ("song", "曲"),
        ("recommend", "おすすめ"),
    )
    with st.container(key="dock"):
        columns = st.columns(4, gap="small")
        for column, (key, label) in zip(columns, items):
            with column:
                if st.button(
                    label,
                    key=f"dock_{key}",
                    type="primary" if selected == key else "secondary",
                    width="stretch",
                ):
                    st.session_state.bottom_tab = key
                    st.rerun()


def _show_place(place, *, include_songs: bool = True) -> None:
    if not place:
        return
    detail = str(place.get("detail") or place.get("kind") or "")
    address = str(place.get("address") or "")
    visits = int(place.get("visits") or 0)
    meta = " · ".join(part for part in (detail, address, f"訪れた回数 {visits}回" if visits else "") if part)
    song = str(place.get("song") or "") if include_songs else ""
    artist = str(place.get("artist") or "") if include_songs else ""
    song_line = f"{html.escape(song)} / {html.escape(artist)}" if song and artist else ""
    st.markdown(
        "<div class='place-card'>"
        f"<p class='place-name'>{html.escape(str(place.get('name') or ''))}</p>"
        + (f"<p class='place-meta'>{html.escape(meta)}</p>" if meta else "")
        + (f"<p class='place-kicker'>この場所の曲</p><p class='place-song'>{song_line}</p>" if song_line else "")
        + "</div>",
        unsafe_allow_html=True,
    )
    if include_songs:
        _show_my_pin_song(place)
        preview = place.get("preview")
        if preview:
            st.audio(preview)
        show_songs(place)


def _show_my_pin_song(place: dict[str, Any]) -> None:
    pin_id = place.get("mine_id")
    user = st.session_state.get("user") or ""
    pin = accounts.get_pin(user, pin_id) if pin_id else None
    if pin is None:
        return
    st.markdown("<p class='section-title songs-title'>このピンの曲</p>", unsafe_allow_html=True)
    show_pin_song(pin["song_id"], pin["title"], pin["artist"])
    if st.button("このピンを消す", key=f"pin_delete_{pin['id']}"):
        accounts.delete_pin(user, pin["id"])
        st.session_state.map_search = None
        st.session_state.map_history = [item for item in _places() if item.get("mine_id") != pin["id"]]
        st.rerun()


if __name__ == "__main__":
    main()
