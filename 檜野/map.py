"""画面と map_ui/index.html の地図をつなぐ。"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import streamlit.components.v1 as components

_LABEL_MAP = components.declare_component(
    "label_map",
    path=str(Path(__file__).resolve().parent / "map_ui"),
)


def label_map(
    *,
    lat: float,
    lon: float,
    zoom: float,
    move: int,
    pin: dict[str, Any] | None,
    favorites: list[dict[str, Any]] | None = None,
    landmarks: list[dict[str, Any]] | None = None,
    mine: list[dict[str, Any]] | None = None,
    drop_mode: bool = False,
    here: dict[str, float] | None = None,
    height: int = 560,
) -> dict[str, Any] | None:
    value = _LABEL_MAP(
        lat=float(lat),
        lon=float(lon),
        zoom=float(zoom),
        move=int(move),
        pin=pin,
        favorites=list(favorites or []),
        landmarks=list(landmarks or []),
        mine=list(mine or []),
        dropMode=bool(drop_mode),
        here=here,
        height=int(height),
        default=None,
        key="musiz-label-map",
    )
    return value if isinstance(value, dict) else None
