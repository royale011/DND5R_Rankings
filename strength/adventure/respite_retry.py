"""Bounded retry costs on the first-gem lane. No route or day is awarded.

Only consecutive check opportunities are counted, not movement, opening the
doors, fighting, or any travel clock. The observer threshold belongs to the
referee. A more demanding personal standard is set separately, before play.
"""

from __future__ import annotations

from fractions import Fraction as F
from pathlib import Path
from functools import lru_cache
import argparse
import json
from . import (
    storm_edition as storm,
    storm_cove_edition as cove,
    field_experiments as field,
)
from .chain_checks import faces
from .field_challenges import Check
from .field_profiles import require
from .live_pilot import ROOT, sha, write
from .school_receipts import ACTORS
from .validation import encode, digest

MODES = ("once", "lock", "hidden", "aim-high")
LIMITS = (3, 4, 6, 10, 20)
CRITERION = 20


def ledger(stealth, tools, *, checks, mode, passive):
    """Conditional probability of entering, operating both locks and staying unnoticed."""
    require(
        type(checks) is int
        and 3 <= checks <= 80
        and mode in MODES
        and type(passive) is int,
        "invalid trial",
    )
    p_lock = sum((w for total, w in faces(tools, False) if total >= 20), F(0))
    stats = faces(stealth, False)

    @lru_cache(None)
    def left(n, k):
        if k == 0:
            return F(1)
        if n < k:
            return F(0)
        return p_lock * left(n - 1, k - 1) + (1 - p_lock) * (
            left(n - 1, k) if mode != "once" else 0
        )

    @lru_cache(None)
    def approach(n):
        result = F(0)
        for total, w in stats:
            hide = total >= 15
            # No result is guessed from a guard's hidden Passive Perception.
            # 'aim-high' is a permissive counterfactual allowing a player
            # to abandon a successful concealment and try for a higher roll.
            if n > 3 and (
                (mode == "hidden" and not hide)
                or (mode == "aim-high" and total < CRITERION)
            ):
                result += w * approach(n - 1)
            elif hide and total > passive:
                result += w * left(n - 1, 2)
        return result

    return dict(locks=left(checks - 1, 2), joint=approach(checks))


def render(native):
    j = json.loads(ACTORS.read_bytes())
    (info,) = [r for r in j["levels"] if r["level"] == 10]
    rows = field.read_level(native, info)
    (ref,) = [r for r in rows if r["key"] == "Ref"]
    (guide,) = [a for a in ref["helpers"] if a["rank"] == {"Guide": 10}]
    skills = field.convert(guide)
    g = Check(7, 1, False, True)
    require(skills["Tools"] == skills["Stealth"] == g, "changed guide")
    # The Rogue is the specific 2D scout. Check the real growth witness
    # and pinned skills rather than borrowing the Guide tool column.
    (r,) = [
        r
        for r in rows
        if r["key"] == "Rogue" and r["variant"] == "same" and r["f"] == r["a"] == 0
    ]
    rogue = field.convert(r["actor"])["Stealth"]
    require(rogue == Check(13, 10, False, True), "changed Rogue")
    # Tools alone omits Sleight expertise on the older 13-column sheet.
    from strength.resources import cold_cards

    cold_cards.modules()
    import cards

    require(
        Path(cards.__file__).resolve()
        == ROOT / "docs/work-notes/base-class-trial/cards.py"
        and sha(Path(cards.__file__).read_bytes()) == storm.CARDS_SHA,
        "unreviewed source card",
    )
    actual = cards.Card("Rogue", 10)
    require(
        not actual.gear
        and actual.trained("Sleight")
        and actual.expert("Sleight")
        and actual.mod("Sleight", "dex") == 13
        and actual.stat("dex") == 5
        and field.convert(r["actor"])["Tools"].modifier == 9,
        "missing actual lock proficiency",
    )
    talent = json.loads(
        (ROOT / "5etools-src/data/class/class-rogue.json").read_bytes()
    )["classFeature"][38]
    require(
        digest(talent)
        == "e91fb3fe3b0b06ba15809c8cc7b3892085868fbb7c715fcd49abf45263cf8b1d"
        and talent["level"] <= 10,
        "unverified Reliable Talent",
    )
    raw = storm.rules()
    site = cove.sources()
    book = json.loads((ROOT / "5etools-src/data/book/book-xdmg.json").read_bytes())
    retry = book["bookData"][0]["data"][1]["entries"][6]["entries"][5]["entries"][2]
    require(
        digest(retry)
        == "ac87977162e5cac6741c2301467afddbd661f987edde744eceed1a6a18725fcd",
        "check retry rule",
    )
    lock = json.loads((ROOT / "5etools-src/data/items.json").read_bytes())["item"][1282]
    require(
        digest(lock)
        == "be5014a16a65f03fdb365150d9040aec42f43ade6680359f144595d8950e43c5",
        "check tool rule",
    )
    require(
        max(raw[t]["row"]["passive"] for t in ("Assassin", "Mage", "Pirate")) == 16,
        "changed watch",
    )
    refs = {
        k: (raw.get(k) or site[k])["ref"]
        for k in (
            "Hide",
            "Passive Perception",
            "Assassin",
            "B5",
            "B6",
            "tools",
            "Thieves' Tools",
        )
    }
    actors = {"Guide": (g, g), "Rogue": (rogue, Check(13, 10, True, True))}
    results = {}
    for key, (stealth, tools) in actors.items():
        for observation in ["audible", "masked"]:
            for mode in MODES:
                results[f"{key}/{observation}/{mode}"] = [
                    {
                        k: str(v)
                        for k, v in ledger(
                            stealth,
                            tools,
                            checks=n,
                            mode=mode,
                            passive=16 if observation == "audible" else 0,
                        ).items()
                    }
                    for n in LIMITS
                ]
    return dict(
        rankEligible=False,
        native=info["native"],
        rogue=r["digest"],
        refs=refs,
        growth=storm.CARDS_SHA,
        talent=digest(talent),
        tryingAgain=digest(retry),
        basicLock=digest(lock),
        standards=dict(public=15, voluntary=CRITERION, observer=16, lock=20),
        limits=LIMITS,
        results=results,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("native", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    require(not a.out.exists(), "use a new destination")
    write(a.out, encode(render(a.native)))
