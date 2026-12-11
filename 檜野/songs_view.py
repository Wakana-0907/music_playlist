"""地図で押した場所のカードの下に、おすすめの曲を出す。

担当：音楽×地図の接続
曲を選ぶのは music/for_place.py の recommend_for_place()。このファイルは画面に並べるだけ。
app.py からは show_songs(place) を1回呼ぶ。

推薦の検証用に、曲の一覧の上の「検証：日時・天気を変えて試す」で、日付・時刻・天気を指定できる。
点数の内訳と、上位10曲まで表示することもできる。
URL の後ろに ?at=2026-08-15T17:00 を付けて開くと、最初からその日時が指定された状態になる。
"""

from __future__ import annotations

import html
import sys
import zlib
from datetime import date, datetime, time
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

# リポジトリのフォルダ（檜野 の1つ上）を読み込み先に足して、music を import できるようにする
_ROOT = str(Path(__file__).resolve().parent.parent)
if _ROOT not in sys.path:
    sys.path.append(_ROOT)

from music import accounts, recommender  # noqa: E402
from music.links import build_links, build_players, load_song_links  # noqa: E402
from music.for_place import JAPAN, PlaceError, recommend_for_place  # noqa: E402


# 検証用の選択肢
TIME_PRESETS = {"朝 7:00": time(7, 0), "昼 13:00": time(13, 0), "夕方 17:00": time(17, 0), "夜 21:00": time(21, 0)}
MATRIX_WEATHERS = ["晴れ", "曇り", "雨", "雪"]


@st.cache_data(ttl=600, show_spinner=False)
def _recommend(
    name: str, lat: float, lon: float, kind: str, subclass: str, layer: str, at: str, weather: str, count: int,
    feedback: tuple = (),
    genres: tuple = (),
) -> dict:
    """同じ場所を何度も押したときに計算し直さないよう、10分間だけ結果を覚えておく。"""
    place = {"name": name, "lat": lat, "lon": lon, "kind": kind, "subclass": subclass, "layer": layer}
    get_weather = None
    if weather != "自動":
        fixed = None if weather == "不明" else weather
        get_weather = lambda _lat, _lon: fixed  # noqa: E731
    return recommend_for_place(place, feedback_scores=dict(feedback), now=_parse_at(at), get_weather=get_weather, count=count, genres=list(genres))


# 地図の下の選択欄で選べるもの。選ばなければ「いま」（今の日本時間・今の天気）
SEASON_PICKS = {"春": (4, 5), "夏": (8, 15), "秋": (10, 10), "冬": (1, 15), "クリスマス": (12, 24)}
SLOT_PICKS = {"朝": time(7, 0), "昼": time(13, 0), "夕方": time(17, 0), "夜": time(21, 0)}
WEATHER_PICKS = ["自動", "晴れ", "曇り", "雨", "雪"]


def show_conditions() -> None:
    """地図の下に出す、曲の条件（天気・季節・時間帯）の選択欄。選んだ条件で、ピンの曲が変わる。"""
    _styles()
    st.session_state.setdefault("check_weather", "自動")
    st.session_state.setdefault("check_detail", False)
    with st.container(key="conditions"):
        st.markdown("<p class='conditions-title'>曲の条件</p>", unsafe_allow_html=True)
        st.segmented_control("天気", WEATHER_PICKS, key="check_weather")
        st.pills("季節", list(SEASON_PICKS), key="check_season")
        st.pills("時間帯", list(SLOT_PICKS), key="check_slot")
        st.caption("選ばなければ、いまの日時と天気で選びます。場所は地図で押してください。")
        st.toggle("点数の内訳と上位10曲を表示", key="check_detail")


def _check_settings() -> tuple[str, str, bool]:
    """
    選んだ条件から、(日時の文字列, 天気, 内訳を出すか) を返す。
    日時の文字列は "2026-08-15T17:00" の形。季節も時間帯も選んでいないときは空文字（＝今の日本時間）。
    """
    from_url = _parse_at(str(st.query_params.get("at") or ""))
    season = st.session_state.get("check_season")
    slot = st.session_state.get("check_slot")
    at = ""
    if season or slot:
        base = from_url or datetime.now(JAPAN)
        day = date(base.year, *SEASON_PICKS[season]) if season else base.date()
        clock = SLOT_PICKS[slot] if slot else base.time().replace(second=0, microsecond=0)
        at = datetime.combine(day, clock).strftime("%Y-%m-%dT%H:%M")
    elif from_url:
        at = from_url.strftime("%Y-%m-%dT%H:%M")
    weather = st.session_state.get("check_weather") or "自動"
    return at, weather, bool(st.session_state.get("check_detail"))


def _parse_at(text: str) -> datetime | None:
    """URL の ?at=2026-08-15T17:00 を日時にする。無い・読めないときは None（＝今の日本時間）。"""
    if not text:
        return None
    try:
        return datetime.fromisoformat(text).replace(tzinfo=JAPAN)
    except ValueError:
        return None


def show_songs(place: dict) -> None:
    _styles()
    at, weather_choice, detail = _check_settings()
    try:
        result = _recommend(
            str(place.get("name") or ""),
            float(place["lat"]),
            float(place["lon"]),
            str(place.get("map_kind") or ""),
            str(place.get("map_subclass") or ""),
            str(place.get("map_layer") or ""),
            at,
            weather_choice,
            10 if detail else 5,
            tuple(sorted(_feedback().items())),
            _genres(),
        )
    except (PlaceError, KeyError, TypeError, ValueError):
        st.caption("この場所では曲を選べませんでした。")
        return

    context = result["context"]
    moods = "".join(f"<span class='mood'>{html.escape(m['tag'])}</span>" for m in result["moods"])
    weather = context.get("weather") or "天気不明"
    sun = f"（日の入り {context['sunset']}）" if context.get("sunset") else ""
    when = (
        "<p class='songs-when'>選んだ条件で選んでいます</p>" if at
        else "<p class='songs-when now'>今の日時で選んでいます</p>"
    )
    st.markdown(
        "<p class='section-title songs-title'>この場所に合う曲</p>"
        + when +
        f"<p class='songs-context'>{html.escape(context['place_type'])} ・ {html.escape(weather)} ・ "
        f"{html.escape(context['time_of_day'])}{html.escape(sun)} ・ {html.escape(context['season'])}（{context['month']}月{context['day']}日）</p>"
        f"<div class='moods'>{moods}</div>",
        unsafe_allow_html=True,
    )
    if _genres():
        st.caption("好きなジャンル（" + "・".join(_genres()) + "）を優先して選んでいます")

    if not result["songs"]:
        st.caption("合う曲が見つかりませんでした。")
        return

    # app.py の「iframe を画面いっぱいの高さにする」指定が再生プレイヤーに効かないよう、
    # 曲の一覧を songs という名前の入れ物に入れ、_styles() で高さを指定し直す
    with st.container(key="songs"):
        for rank, song in enumerate(result["songs"], start=1):
            _show_song(song, rank if detail else None, rate=True)

def show_song_catalog() -> None:
    """登録されている曲を検索し、各音楽サービスへのリンクを表示する。"""
    _styles()
    st.markdown("<p class='section-title'>曲</p>", unsafe_allow_html=True)
    query = st.text_input("曲名・アーティストで検索", key="song_catalog_query").strip().casefold()
    song_links = load_song_links()
    songs = recommender.load_songs()
    if not query:
        show_ranking(songs)
    if query:
        songs = [
            song for song in songs
            if query in song["title"].casefold() or query in song["artist"].casefold()
        ]
    if not songs:
        st.caption("該当する曲がありません。")
        return

    st.caption(f"{len(songs)}曲")
    for song in songs:
        tags = [
            f"{label}: {'・'.join(song[key])}"
            for key, label in (
                ("moods", "ムード"),
                ("seasons", "季節"),
                ("scenes", "場面"),
                ("places", "ゆかりの地"),
            )
            if song[key]
        ]
        _show_song(
            {
                **song,
                "reason": " / ".join(tags) if tags else "登録曲",
                "links": build_links(song, song_links),
                "players": build_players(song, song_links),
            },
            include_player=False,
        )


def show_ranking(songs: list[dict]) -> None:
    """みんなの「好き」とピンに付けられた回数が多い曲を、上位10曲まで出す。"""
    by_id = {song["id"]: song for song in songs}
    rows = [item for item in accounts.ranking(10) if item["song_id"] in by_id]
    st.markdown("<p class='section-title'>みんなのランキング</p>", unsafe_allow_html=True)
    if not rows:
        st.caption("まだランキングはありません。曲の 👍 好き や、ピンに付けた曲が集まるとここに出ます。")
        return
    table = []
    for number, item in enumerate(rows, start=1):
        song = by_id[item["song_id"]]
        detail = " · ".join(
            part for part in (f"👍 {item['likes']}" if item["likes"] else "", f"📍 {item['pins']}" if item["pins"] else "") if part
        )
        table.append({"順位": number, "曲": f"{song['title']} — {song['artist']}", "みんなの反応": detail})
    st.table(table)


def show_weather_time_recommendations(place: dict) -> None:
    """場所・日付・天気を選んで、時間帯ごとのおすすめを比較する。"""
    from_url = _parse_at(str(st.query_params.get("at") or ""))
    st.session_state.setdefault("recommendation_date", from_url.date() if from_url else datetime.now(JAPAN).date())
    st.session_state.setdefault("recommendation_weather", MATRIX_WEATHERS[0])

    date_column, weather_column = st.columns([1, 2])
    with date_column:
        selected_date = st.date_input("日付", key="recommendation_date")
    with weather_column:
        weather = st.segmented_control("天気", MATRIX_WEATHERS, key="recommendation_weather")

    weather = weather or MATRIX_WEATHERS[0]
    st.caption(f"{selected_date:%Y年%m月%d日} ・ {weather}の日")

    rows = []
    for label, preset_time in TIME_PRESETS.items():
        at = datetime.combine(selected_date, preset_time).strftime("%Y-%m-%dT%H:%M")
        try:
            result = _recommend(
                str(place.get("name") or ""),
                float(place["lat"]),
                float(place["lon"]),
                str(place.get("map_kind") or ""),
                str(place.get("map_subclass") or ""),
                str(place.get("map_layer") or ""),
                at,
                weather,
                3,
                (),
                _genres(),
            )
        except (PlaceError, KeyError, TypeError, ValueError):
            st.caption("この場所ではおすすめを表示できませんでした。")
            return

        recommendations = "\n".join(
            f"{index}. {song['title']} — {song['artist']}"
            for index, song in enumerate(result["songs"], start=1)
        ) or "該当する曲がありません"
        rows.append({"時間帯": label, "おすすめ曲": recommendations})

    with st.container(key="recommendation-table"):
        st.table(rows)


def _points_text(song: dict) -> str:
    """点数の内訳を「ゆかりの地（湘南） +5 ／ 8月 +3 … ＝ 13点」の形にする。"""
    parts = []
    for name, value in song.get("points", []):
        number = int(value) if float(value).is_integer() else value
        parts.append(f"{name} {'+' if value >= 0 else ''}{number}")
    score = int(song["score"]) if float(song["score"]).is_integer() else song["score"]
    return (" ／ ".join(parts) or "加点なし") + f" ＝ {score}点"


def _genres() -> tuple:
    """ログインで選んだ好きなジャンル。曲を選ぶときに加点する。"""
    return tuple(st.session_state.get("profile_genres") or ())


def _feedback() -> dict[str, int]:
    """曲ごとの評価（1＝好き、-1＝合わない）。ログインができるまでは、この画面を開いている間だけ覚える。"""
    if "song_feedback" not in st.session_state:
        user = st.session_state.get("user") or ""
        st.session_state["song_feedback"] = accounts.get_likes(user) if user else {}   # ログイン中の人の評価を読み込む
    return st.session_state["song_feedback"]


def _rate_buttons(song_id: str) -> None:
    current = _feedback().get(song_id, 0)
    with st.container(key=f"rate_{song_id}"):
        like, dislike = st.columns(2, gap="small")
        for column, value, label in ((like, 1, "👍 好き"), (dislike, -1, "👎 合わない")):
            with column:
                shown = f"✓ {label}" if current == value else label
                if st.button(shown, key=f"rate_{value}_{song_id}", width="stretch"):
                    if current == value:
                        _feedback().pop(song_id, None)
                    else:
                        _feedback()[song_id] = value
                    user = st.session_state.get("user")
                    if user:
                        accounts.set_like(user, song_id, _feedback().get(song_id, 0))   # みんなのランキング用に保存
                    st.rerun()


def catalog_options() -> dict[str, dict]:
    """曲一覧から選ぶときの選択肢。「曲名 — アーティスト」→ 曲。"""
    return {f"{song['title']} — {song['artist']}": song for song in recommender.load_songs()}


def show_pin_song(song_id: str, title: str, artist: str) -> None:
    """自分のピンに付けた曲を、曲のカード（リンク・プレイヤー付き）で出す。一覧にない曲は、検索リンクだけ出す。"""
    _styles()
    links = load_song_links()
    base = next((song for song in recommender.load_songs() if song_id and song["id"] == song_id), None)
    song = dict(base) if base else {"id": "", "title": title, "artist": artist, "youtube_id": ""}
    song["reason"] = "あなたが選んだ曲です" if base else "あなたが入力した曲です"
    song["links"] = build_links(song, links)
    song["players"] = build_players(song, links)
    with st.container(key="songs_pin"):
        _show_song(song)


def _show_song(song: dict, rank: int | None = None, *, include_player: bool = True, rate: bool = False) -> None:
    links = ""
    for link in song["links"]:
        label = link["label"] if link["direct"] else link["label"] + " で探す"
        css = "app-link" if link["direct"] else "app-link search"
        links += f"<a class='{css}' href='{html.escape(link['url'])}' target='_blank' rel='noopener'>{html.escape(label)}</a>"

    title = (f"{rank}. " if rank else "") + song["title"]
    detail = f"<p class='song-points'>{html.escape(_points_text(song))}</p>" if rank else ""
    st.markdown(
        "<div class='song-card'>"
        f"<p class='song-title'>{html.escape(title)}</p>"
        f"<p class='song-artist'>{html.escape(song['artist'])}</p>"
        f"<p class='song-reason'>{html.escape(song['reason'])}</p>"
        + detail +
        f"<div class='app-links'>{links}</div>"
        "</div>",
        unsafe_allow_html=True,
    )
    if rate:
        _rate_buttons(str(song["id"]))
    if not rank and include_player:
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
        .st-key-conditions, .st-key-newpin {
            margin: 0.6rem 0 0.2rem; padding: 0.8rem 1rem 0.5rem; background: #ffffff;
            border-radius: 18px; box-shadow: 0 8px 24px rgba(22, 50, 74, 0.08);
        }
        .st-key-conditions button[aria-checked="true"] {
            color: #1b7fbf !important; border-color: #1b7fbf !important; background: #e3f1fb !important;
        }
        .stMarkdown .conditions-title { margin: 0 0 0.3rem; color: #16324a; font-size: 1.05rem; font-weight: 700; }
        .st-key-conditions [data-testid="stWidgetLabel"] p, .st-key-newpin [data-testid="stWidgetLabel"] p { color: #16324a !important; font-weight: 700; opacity: 1; }
        .st-key-conditions [data-testid="stWidgetLabel"], .st-key-newpin [data-testid="stWidgetLabel"] { opacity: 1 !important; }
        .stMarkdown .songs-when { margin: -0.4rem 0 0.2rem; color: #c0392b; font-size: 0.8rem; font-weight: 700; }
        .stMarkdown .songs-when.now { color: #5c6b7a; }
        .stMarkdown .songs-context { margin: 0 0 0.4rem; color: #5c6b7a; font-size: 0.85rem; font-weight: 700; }
        .stMarkdown .song-points {
            margin: 0.4rem 0 0; padding: 0.35rem 0.6rem; background: #f4f8fc; border-radius: 8px;
            color: #16324a; font-size: 0.78rem; font-family: ui-monospace, Menlo, monospace;
        }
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
        .st-key-recommendation-table table {
            width: 100% !important;
            table-layout: fixed !important;
        }
        .st-key-recommendation-table th:first-child,
        .st-key-recommendation-table td:first-child { width: 24%; }
        .st-key-recommendation-table th:last-child,
        .st-key-recommendation-table td:last-child {
            width: 76%;
            white-space: pre-wrap;
            overflow-wrap: anywhere;
        }
        .stMarkdown .app-link {
            display: inline-block; margin: 0 0.4rem 0.3rem 0; padding: 0.25rem 0.75rem;
            border: 1px solid #1b7fbf; background: #1b7fbf; color: #ffffff !important;
            border-radius: 999px; font-size: 0.8rem; font-weight: 700; text-decoration: none;
        }
        .stMarkdown .app-link.search { background: #ffffff; color: #1b7fbf !important; }
        [data-testid="stHorizontalBlock"]:has([class*="st-key-rate_"]) { flex-wrap: nowrap !important; gap: 0.4rem !important; }
        [data-testid="stHorizontalBlock"]:has([class*="st-key-rate_"]) [data-testid="stColumn"] { min-width: 0 !important; }
        .st-key-songs [class*="st-key-rate_"] { margin-top: 0.4rem; }
        .st-key-songs [class*="st-key-rate_"] button { min-height: 2.4rem; font-size: 0.85rem; white-space: nowrap; }
        .st-key-songs [class*="st-key-player_youtube"] iframe, .st-key-songs_pin [class*="st-key-player_youtube"] iframe { height: 200px !important; min-height: 0; border-radius: 12px; }
        .st-key-songs [class*="st-key-player_spotify"] iframe, .st-key-songs_pin [class*="st-key-player_spotify"] iframe { height: 80px !important; min-height: 0; border-radius: 12px; }
        </style>
        """,
        unsafe_allow_html=True,
    )
