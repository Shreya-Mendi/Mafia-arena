"""Hand-drawn character avatars via DiceBear's *Open Peeps* style.

Open Peeps (Pablo Stanley, CC0) is a hand-drawn, inked character library — the
closest ready-made match to the messenger.abeto.co look. DiceBear renders it to
SVG. We fetch each character once, cache it under assets/avatars/, and inline the
SVG into the page so the finished HTML is self-contained (no network at view time).

If the network is unavailable the caller gets None and can fall back to the
procedural inked character.
"""
from __future__ import annotations

import hashlib
import re
import urllib.parse
import urllib.request
from pathlib import Path

STYLE = "notionists"
API = "https://api.dicebear.com/9.x/{style}/svg"
CACHE = Path(__file__).resolve().parent.parent / "assets" / "avatars"
_META = re.compile(r"<metadata.*?</metadata>", re.DOTALL)
_WH = re.compile(r'\s(width|height)="[^"]*"')


def avatar_svg(name: str, color: str | None = None, seed: str | None = None,
               **opts) -> str | None:
    """Return an inline Open Peeps SVG for a character, or None if unfetchable."""
    params: dict = {"seed": seed or name, "radius": 0, "size": 220}
    if color:
        params["clothingColor"] = color.lstrip("#")
    params.update(opts)

    key = hashlib.md5(f"{STYLE}|{sorted(params.items())}".encode()).hexdigest()[:16]
    cached = CACHE / f"{key}.svg"
    if cached.exists():
        return cached.read_text()

    url = API.format(style=STYLE) + "?" + urllib.parse.urlencode(params)
    try:
        with urllib.request.urlopen(url, timeout=20) as r:
            svg = r.read().decode()
    except Exception:
        return None

    svg = _META.sub("", svg)          # drop RDF metadata block (keeps files small)
    svg = _WH.sub("", svg, count=2)   # strip width/height so CSS controls size
    CACHE.mkdir(parents=True, exist_ok=True)
    cached.write_text(svg)
    return svg


def avatar_map(setup: list[dict]) -> dict[str, str]:
    """Fetch/caches avatars for every seat; omit any that fail (caller falls back)."""
    out: dict[str, str] = {}
    for p in setup:
        svg = avatar_svg(p["name"], color=p.get("color"), seed=p.get("name"))
        if svg:
            out[p["name"]] = svg
    return out
