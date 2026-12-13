"""Independent checks for the entrance model. Finite dice are counted, not fitted."""

from fractions import Fraction as F
from itertools import product
from math import dist

from . import expedition_supply
from .field_profiles import require


def audible(distance, unit):
    """2024 XDMG p.34. Equality is inside the hearing range."""
    require(
        type(distance) is int and distance > 0 and unit in (5, 10),
        "invalid hearing condition",
    )
    return F(
        sum((a + b) * unit >= distance for a, b in product(range(1, 7), repeat=2)), 36
    )


def clean_pass(guidance):
    """Skill and save both -1, DC 5 after fixing a rope. Falling ends THIS check."""
    passes = falls = 0
    dice = range(1, 5) if guidance else [0]
    for a, b, c in product(range(1, 21), dice, range(1, 21)):
        total = a - 1 + b
        passes += total >= 5
        falls += total <= 0 and c - 1 < 10
    return F(passes, passes + falls)


def compare(distance):
    """One ambient sample, no new listeners on this route. This is only
    the chance of an uninterrupted passage before contact. Also show a
    second hearing sample at the first voice, not one check per creature.
    """
    quiet = 1 - audible(distance, 5)
    voice = 1 - audible(distance, 10)
    guided = clean_pass(True) ** 4
    ordinary = clean_pass(False) ** 4
    return {
        k: str(v)
        for k, v in {
            "both": voice * guided**2,
            "downOnly": quiet * guided * ordinary,
            "neither": quiet * ordinary**2,
            "freshSampleAtVoice": quiet * voice * guided**2,
        }.items()
    }


def geometry():
    """Clickable region outlines are not collision geometry. Do not infer
    observer positions or acoustic path lengths from box centers.
    """
    _, e = expedition_supply.evidence()
    image = e["map"]
    points = {r["area"]: r["points"] for r in image["mapRegions"]}
    areas = [points[k] for k in ("05f", "06b")]

    def bbox(polygon):
        x, y = zip(*polygon, strict=True)
        return [min(x), min(y), max(x), max(y)]

    boxes = [bbox(p) for p in areas]
    centers = [((a + c) / 2, (b + d) / 2) for a, b, c, d in boxes]
    widths = [bbox(points["04b"])[3] - bbox(points["04b"])[1], image["grid"]["size"]]
    pixels = [dist(a, b) for a, b in product(*areas)]
    return {
        "boxes": boxes,
        "doorRegionHeight": widths[0],
        "grid": image["grid"],
        "samplePixels": [
            round(x, 3) for x in (min(pixels), dist(*centers), max(pixels))
        ],
        "feetPerGridExamples": {
            str(n): round(dist(*centers) * n / widths[1], 2) for n in (5, 10)
        },
        "usableAsFixedPosition": False,
    }


def compute():
    return {
        "outline": geometry(),
        "conditional": {str(d): compare(d) for d in [20, 40, 60, 80, 100, 105, 125]},
        "limit": "quiet approach and screened room, one stationary group; excludes post-contact outcomes",
    }
