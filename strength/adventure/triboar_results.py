"""Paired outcome profiles. Spell selection does not change the seat replaced."""

from collections import Counter, defaultdict
from fractions import Fraction as F

from strength.adventure.chain_catalog import require
from strength.adventure.margin_review import LABELS, classify
from strength.adventure.turn_tables import counts

FIELDS = (
    "cast",
    "hits",
    "kept",
    "escaped",
    "stillOpen",
    "message",
    "arrived",
    "residentAlive",
    "residentDeaths",
    "gap",
    "safe",
    "dead",
    "unknown",
    "selfSafe",
    "othersSafe",
    "mageDead",
    "slot3",
    "damage",
    "kills",
    "immune",
    "affected",
    "giantHeld",
    "giantSkips",
    "skips",
    "lostConcentration",
    "failed",
    "broken",
    "wizardHit",
    "allyHit",
    "redirects",
    "expired",
    "shakes",
    "rod",
)


def summarize(rows):
    grouped = defaultdict(Counter)
    cases = defaultdict(dict)
    for x in rows:
        side = x["side"]
        mode = x["grid"]
        tag = x["trial"]
        origin = x["seed"], mode
        key = side, tag
        require(key not in cases[origin], "double trial")
        cases[origin][key] = x
        require(
            int(x["kept"]) + int(x["escaped"]) + int(x["stillOpen"]) == 1
            and int(x["safe"]) + int(x["dead"]) + int(x["unknown"]) == 4,
            "town state",
        )
        for block in (x["part"], "all"):
            b = grouped[mode, block, side, tag]
            b["n"] += 1
            for k in FIELDS:
                b[k] += int(x[k])
    require(len(cases) == 96 and all(len(z) == 12 for z in cases.values()), "lost pair")
    totals = []
    for (g, p, s, t), b in sorted(grouped.items()):
        require(b["n"] == (48 if p == "all" else 24), "wrong town cohort")
        totals.append(
            {"grid": g, "part": p, "side": s, "trial": t, **counts(b, ("n", *FIELDS))}
        )
    diffs = []
    history = defaultdict(Counter)
    for g in ("square", "alternating"):
        for p in ("A", "B", "all"):
            for a, b in (
                ("fire", "same"),
                ("pattern", "same"),
                ("team", "same"),
                ("pattern", "still"),
                ("team", "pattern"),
                ("focus", "team"),
                ("focus", "pattern"),
                ("focus", "same"),
            ):
                for marker in ("kept", "arrived", "residentAlive", "safe"):
                    now, reference, old, sub = [
                        grouped[g, p, s, k] for k in (a, b) for s in ("party", "ref")
                    ]
                    dx = now[marker] - old[marker]
                    dy = reference[marker] - sub[marker]
                    n = now["n"]
                    interval = lambda x, marker=marker: (
                        x[marker],
                        x[marker] + (x["stillOpen"] if marker == "kept" else 0),
                    )

                    def span(t, r, interval=interval):
                        return interval(t)[0] - interval(r)[1], interval(t)[
                            1
                        ] - interval(r)[0]

                    f = span(now, old)
                    r = span(reference, sub)
                    category = classify((dx, dx), (dy, dy))
                    # Each side may have a different number of unresolved fragments.
                    indices = [
                        v
                        for (_, grid), v in cases.items()
                        if grid == g and (p == "all" or v["party", a]["part"] == p)
                    ]

                    def award(x, s, t, marker=marker):
                        return int(x[s, t][marker])

                    changes = [
                        award(x, "party", a)
                        - award(x, "party", b)
                        - award(x, "ref", a)
                        + award(x, "ref", b)
                        for x in indices
                    ]
                    require(
                        len(changes) == n and sum(changes) == dx - dy, "mismatched seat"
                    )
                    diffs.append(
                        {
                            "grid": g,
                            "part": p,
                            "trial": a,
                            "other": b,
                            "metric": marker,
                            "n": n,
                            "team": dx,
                            "ref": dy,
                            "before": old[marker] - sub[marker],
                            "after": now[marker] - reference[marker],
                            "net": dx - dy,
                            "affected": sum(d != 0 for d in changes),
                            "meanChange": F(dx - dy, n),
                            "direction": category,
                            "possibleLow": f[0] - r[1] if marker == "kept" else "",
                            "possibleHigh": f[1] - r[0] if marker == "kept" else "",
                            "withOpen": classify(f, r) if marker == "kept" else "",
                        }
                    )
                    if p != "all":
                        history[a, b, marker][category] += 1
    return {"streets": totals, "comparisons": diffs}, [
        {"scope": f"area/{a}-{b}/{m}", "n": sum(t.values()), **counts(t, LABELS)}
        for (a, b, m), t in sorted(history.items())
    ]
