"""Counts at a fixed observation point, not task scores or class ranks."""

from collections import Counter, defaultdict
from itertools import product

from . import picket_opener as early
from .chain_catalog import require
from .margin_review import LABELS, classify

p = early.p
EARLY = early.PLANS + ("covered", "coveredSteps")
I = p.I
# These groups can only diverge after a sentry starts running. Other pairs
# deliberately change an earlier action and are compared from arrival instead.
COMMON = {
    "routine": ("none", "stand", "press", "clear", "deep"),
    "chief": ("chiefNone", "chiefStand", "chiefPress"),
    "answer": ("stairs", "letGo", "standFast"),
    "answerLight": ("stairsLight",),
    "covered": ("coveredSteps",),
}
TESTS = {
    "routine": (
        "none",
        "stand",
        "press",
        "clear",
        "deep",
        "chief",
        "withdraw",
        "commit",
        "shield",
        "brush",
        "long",
        "brief",
    ),
    "chief": ("chiefNone", "chiefStand", "chiefPress"),
    "anchor": ("answer", "defendLight", "answerLight"),
    "answer": ("stairs", "letGo", "standFast", "answerLight", "covered"),
    "answerLight": ("stairsLight", "covered"),
    "covered": ("coveredSteps",),
}
FIELDS = [
    "advantage",
    "control",
    "rally",
    "wolf",
    "lost",
    "open",
    "out",
    "runners",
    "saw",
    "window",
    "choice",
    "follow",
    "lighting",
    "paid",
    "freeNow",
    "dash",
    "chaseHit",
    "shot",
    "shots",
    "kill",
    "killed",
    "stillReleased",
    "treatment",
    "switches",
    "redirects",
    "swaps",
    "revealed",
    "prepSeconds",
    "paidSpells",
    "slots",
    "spentKit",
    "dead",
    "zero",
    "standing",
    "controlledWithHelp",
]
EXTRA = ("early", "firstShots", "firstHit", "firstActions")
REASONS = ("attack", "noTurn", "noFreeAction", "light", "lostSight", "unseen", "care", "hold", "recall")


def key(r):
    return r["source"], r["level"], r["seed"]


def index(rows):
    out = defaultdict(dict)
    for r in rows:
        cell = (r["style"], r["grid"], r["case"], r["side"])
        require(key(r) not in out[cell], "repeated start")
        require(
            sum(r[k] for k in ("rally", "control", "wolf", "lost", "open")) == 1
            and r["dead"] + r["zero"] + r["standing"] == 3
            and r["stillReleased"] == r["kill"] * r["wolf"]
            and r["kill"] <= r["shot"] <= r["saw"] <= r["out"]
            and (r["why"] in REASONS) == bool(r["out"]),
            "bad case partition",
        )
        out[cell][key(r)] = r
    return dict(out)


def group(style, grid, case, side, items):
    a = list(items)
    totals = {k: sum(r[k] for r in a) for k in FIELDS}
    why = Counter(x["why"] for x in a)
    require(
        sum(why[k] for k in REASONS) == totals["out"] and why["attack"] == totals["shot"],
        "unexplained runner",
    )
    return {
        "style": style,
        "grid": grid,
        "case": case,
        "side": side,
        "n": len(a),
        **totals,
        **{k: sum(r[k] for r in a) if style in EARLY else None for k in EXTRA},
        **{"reason_" + k: why[k] for k in REASONS},
    }


def panels(ix):
    out = []
    metrics = []
    for arms, places in ((p.STYLES, p.CASES), (EARLY, early.LOCATIONS), (("alarm",), ("camp",))):
        for style, mode, case in product(arms, I.MODES, places):
            full, ref = [ix[style, mode, case, s] for s in I.SIDES]
            common = sorted(full.keys() & ref.keys())
            require(len(common) > 0, "no shared start")
            for side, items in (
                ("full", full.values()),
                ("ref", ref.values()),
                ("all", [*full.values(), *ref.values()]),
            ):
                out.append(group(style, mode, case, side, items))
            for side, items in (("full", full), ("ref", ref)):
                out.append(group(style, mode, case, side + "Pair", [items[k] for k in common]))
            r = {
                "style": style,
                "grid": mode,
                "case": case,
                "n": len(common),
                "fullOnly": len(full) - len(common),
                "refOnly": len(ref) - len(common),
                "sameDriver": sum(full[k]["driver"] == ref[k]["driver"] for k in common),
            }
            for m in ("control", "open", "wolf", "dead", "zero", "rally", "out", "kill", "slots"):
                f, b = [sum(pool[k][m] for k in common) for pool in (full, ref)]
                r.update({m + "Full": f, m + "Ref": b, m + "Delta": f - b})
            metrics.append(r)
    return out, metrics


def comparison(ix, grid, case, a, b):
    keys = [(s, grid, case, side) for s in (a, b) for side in I.SIDES]
    x, y, u, v = (ix[k] for k in keys)
    require(x.keys() == u.keys() and y.keys() == v.keys(), "changing population")
    if b in COMMON.get(a, ()):
        for left, right in ((x, u), (y, v)):
            require(
                all(
                    all(r[t] == right[k][t] for t in ("driver", "start", "untilRun", "flight", "leader"))
                    for k, r in left.items()
                ),
                "decisions leaked ahead of flight",
            )
    joined = sorted(x.keys() & y.keys())
    for source, level in (("both", 0), *product(I.BLOCKS, (1, 2))):
        paired = [k for k in joined if not level or (source, level) == k[:2]]
        if not paired:
            continue
        r = {
            "grid": grid,
            "case": case,
            "base": a,
            "variant": b,
            "source": source,
            "level": level,
            "n": len(paired),
        }
        for m in ("control", "wolf", "open", "dead", "kill", "out", "rally", "slots"):
            da, db = [sum(new[k][m] - old[k][m] for k in paired) for old, new in ((x, u), (y, v))]
            r.update({m + "Change": da, m + "RefChange": db, m + "GapChange": da - db})
            if m == "control":
                r["label"] = classify((da, da), (db, db))
                r["gain"] = sum(u[k][m] > x[k][m] for k in paired)
                r["loss"] = sum(u[k][m] < x[k][m] for k in paired)
                r["refGain"] = sum(v[k][m] > y[k][m] for k in paired)
                r["refLoss"] = sum(v[k][m] < y[k][m] for k in paired)
        yield r


def contrast(ix, history):
    changes = []
    for a, arms in TESTS.items():
        for grid, case, b in product(I.MODES, early.LOCATIONS if a in EARLY else p.CASES, arms):
            changes.extend(comparison(ix, grid, case, a, b))
    updated = list(history)
    for name, stages in (("picket-engagement", p.STYLES), ("picket-opening", EARLY)):
        counts = Counter(r["label"] for r in changes if r["base"] in stages and r["level"])
        updated.append({"scope": name, "n": sum(counts.values()), **{k: counts[k] for k in LABELS}})
    return changes, updated
