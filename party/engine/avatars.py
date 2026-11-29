"""Avatar spec: a tiny dict the screens draw as an inky blob creature."""
import random

SHAPES = ["blob", "box", "tri", "star", "ghost", "bean"]
COLORS = ["#ff5d6c", "#ffc93d", "#c6ff3d", "#4dc3ff", "#d65bff", "#ff8a3d", "#5dffb0", "#ff9de2"]
EYES = ["dots", "wide", "sleepy", "wink", "angry", "stars"]
MOUTHS = ["grin", "o", "flat", "teeth", "tongue", "smirk"]


def clean(spec, taken_colors=(), rng=random):
    """Return a valid avatar from whatever the phone sent, filling gaps randomly."""
    spec = spec if isinstance(spec, dict) else {}
    out = {}
    for key, opts in (("shape", SHAPES), ("eyes", EYES), ("mouth", MOUTHS)):
        v = spec.get(key)
        out[key] = v if v in opts else rng.choice(opts)
    c = spec.get("color")
    if c not in COLORS or (c in taken_colors and len(set(taken_colors)) < len(COLORS)):
        free = [x for x in COLORS if x not in taken_colors] or COLORS
        c = rng.choice(free)
    out["color"] = c
    return out
