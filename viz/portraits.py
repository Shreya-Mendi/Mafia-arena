"""Ghibli-style character portraits via Replicate, inlined into the page.

Generates one soft, cute, Studio-Ghibli-flavoured portrait per character, each in
an outfit matched to their persona, caches the PNGs under assets/portraits/, and
returns them as data: URIs so the finished HTML is self-contained.

Requires REPLICATE_API_TOKEN. If it's unset (or a generation fails) the caller
gets an empty/partial map and falls back to DiceBear avatars, then to the
procedural inked character — so the view always renders.

Model choice
------------
Default is a always-available fast model (`black-forest-labs/flux-schnell`); the
Ghibli look comes from the prompt. For stronger fidelity set REPLICATE_MODEL to a
dedicated Ghibli LoRA model, e.g.:

    export REPLICATE_MODEL="adarshnagrikar14/studio-ai"

`replicate.run(model)` resolves the latest version automatically, so nothing is
pinned to a version hash that could go stale.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import time
import urllib.request
from pathlib import Path

CACHE = Path(__file__).resolve().parent.parent / "assets" / "portraits"
DEFAULT_MODEL = "black-forest-labs/flux-schnell"

# persona keyword -> outfit. First match wins; explicit spec["outfit"] overrides all.
_OUTFIT_RULES = [
    ("analytic", "a tidy tweed waistcoat and round glasses"),
    ("patient", "a tidy tweed waistcoat and round glasses"),
    ("chivalr", "a crisp captain's blazer with gold buttons"),
    ("bold", "a crisp captain's blazer with gold buttons"),
    ("secret", "a sleek dark high-collared suit"),
    ("sly", "a sleek dark high-collared suit"),
    ("deceptive", "a sleek dark high-collared suit"),
    ("trickster", "a mismatched colourful patchwork jester-suit"),
    ("playful", "a mismatched colourful patchwork suit with a bow tie"),
    ("regal", "an elegant pastel gown-suit with a small tiara"),
    ("diplomat", "an elegant pastel blazer with a brooch"),
    ("quiet", "a soft oversized cardigan and a knitted scarf"),
    ("observ", "a soft oversized cardigan and a knitted scarf"),
    ("paranoid", "a rugged buttoned field-coat with many pockets"),
    ("ranger", "a rugged buttoned field-coat with many pockets"),
    ("charming", "a glamorous satin blazer"),
    ("persuasive", "a glamorous satin blazer"),
    ("aggress", "a sharp military-cut jacket"),
    ("cautious", "a neat buttoned cardigan"),
]


def outfit_for(spec: dict) -> str:
    if spec.get("outfit"):
        return spec["outfit"]
    persona = (spec.get("persona", "") + " " + spec.get("intent", "")).lower()
    for key, outfit in _OUTFIT_RULES:
        if key in persona:
            return outfit
    return "a smart tailored suit"


def build_prompt(spec: dict) -> str:
    outfit = outfit_for(spec)
    persona = spec.get("persona", "a friendly character")
    return (
        f"Studio Ghibli style cute character portrait, {persona}, "
        f"wearing {outfit}, soft hand-painted watercolour, warm expressive big eyes, "
        f"gentle cinematic lighting, wholesome, upper body facing forward, "
        f"plain soft pastel background, highly detailed anime illustration"
    )


def _to_bytes(item) -> bytes | None:
    """Normalise a Replicate output element to PNG/JPEG bytes."""
    if hasattr(item, "read"):                 # FileOutput
        return item.read()
    s = str(item)
    if s.startswith("http"):
        try:
            with urllib.request.urlopen(s, timeout=60) as r:
                return r.read()
        except Exception:
            return None
    if s.startswith("data:"):
        return base64.b64decode(s.split(",", 1)[1])
    return None


def _cache_path(spec: dict, model: str, extra: dict) -> Path:
    key = hashlib.md5(f"{model}|{build_prompt(spec)}|{extra}".encode()).hexdigest()[:16]
    return CACHE / f"{key}.png"


def portrait_uri(spec: dict, model: str, extra: dict) -> str | None:
    prompt = build_prompt(spec)
    cached = _cache_path(spec, model, extra)
    if cached.exists():
        raw = cached.read_bytes()
    else:
        try:
            import replicate  # lazy
        except ImportError:
            return None
        # Retry with backoff — the free tier throttles prediction creation
        # (6/min, burst 1), so a rate-limited call just needs to wait and retry.
        out = None
        cur = prompt
        for attempt in range(6):
            try:
                out = replicate.run(model, input={"prompt": cur, **extra})
                break
            except Exception as e:
                msg = str(e).lower()
                if "429" in msg or "throttl" in msg:
                    wait = 12 + attempt * 4
                    print(f"    (rate-limited, waiting {wait}s…)")
                    time.sleep(wait)
                    continue
                if "sensitive" in msg or "e005" in msg or "flag" in msg:
                    # spurious safety flag — soften and retry (still cached under
                    # the original key so the view finds it)
                    cur = ("wholesome family-friendly Studio Ghibli style cute "
                           f"cartoon character, {spec.get('persona','')}, "
                           f"wearing {outfit_for(spec)}, soft watercolour, big kind "
                           "eyes, gentle smile, plain pastel background")
                    print("    (content-flagged, softening prompt…)")
                    time.sleep(2)
                    continue
                print(f"  ! portrait failed for {spec.get('name')}: {msg[:200]}")
                return None
        if out is None:
            print(f"  ! portrait gave up for {spec.get('name')} (still throttled)")
            return None
        item = out[0] if isinstance(out, (list, tuple)) else out
        raw = _to_bytes(item)
        if not raw:
            return None
        CACHE.mkdir(parents=True, exist_ok=True)
        cached.write_bytes(raw)
    return "data:image/png;base64," + base64.b64encode(raw).decode()


def _ensure_env() -> None:
    """Load the project .env so tokens/model are present no matter the entry point."""
    if os.environ.get("REPLICATE_API_TOKEN"):
        return
    envp = Path(__file__).resolve().parent.parent / ".env"
    if not envp.exists():
        return
    for line in envp.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v


def portrait_map(setup: list[dict]) -> dict[str, str]:
    """Cached Ghibli portrait per seat; generate the rest only if a token exists.

    Cached art is always used (no token required); only *new* generation needs the
    Replicate token. Free-tier throttles to ~6 creations/min, so new ones are paced.
    """
    _ensure_env()
    # Generation is OFF by default (Replicate costs money). Cached portraits are
    # always reused for free; set ARENA_GEN_PORTRAITS=1 to allow NEW generation.
    gen_enabled = os.environ.get("ARENA_GEN_PORTRAITS", "0") == "1"
    has_token = gen_enabled and bool(os.environ.get("REPLICATE_API_TOKEN"))
    model = os.environ.get("REPLICATE_MODEL", DEFAULT_MODEL)
    extra = json.loads(os.environ.get("REPLICATE_EXTRA", "{}"))
    pace = float(os.environ.get("REPLICATE_PACE", "11"))
    out: dict[str, str] = {}
    first_new = True
    for p in setup:
        cp = _cache_path(p, model, extra)
        if cp.exists():                                    # cached = free, always use
            out[p["name"]] = "data:image/png;base64," + \
                base64.b64encode(cp.read_bytes()).decode()
            continue
        if not has_token:                     # generation disabled → free fallback
            continue
        if not first_new:
            time.sleep(pace)
        first_new = False
        print(f"  · portrait: {p['name']} ({outfit_for(p)}) …", flush=True)
        uri = portrait_uri(p, model, extra)
        if uri:
            out[p["name"]] = uri
    return out
