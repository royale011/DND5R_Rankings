"""Keep the source gap, trigger opportunity, observed benefit and unresolved follow-up separate."""

from collections import Counter, defaultdict

from strength.adventure import ability_outcomes as study
from strength.adventure.chain_catalog import require

REPEATS = study.repeat.intervention_trials.STEPS


# Count unique starts. An opening with many activations is still only one start.
def check_sites(ledger, area, rep):
    sites = (
        {"trail", "station"}
        if area == "road"
        else {"den", "overhang", "mouth", "exit-" + area}
    )
    totals = Counter()
    for room, samples in ledger.items():
        if room in sites:
            for sample in samples[:rep]:
                for value in sample.values():
                    totals.update(value)
    return Counter(
        {
            k + "Start": int(totals[k] > 0)
            for k in ("seen", "met", "fired", "spent", "shared")
        }
    )


def exposure(ledger, rooms, tag, grid, arm):
    for room, samples in ledger.items():
        for sample in samples:
            for key, value in sample.items():
                t = rooms[tag, grid, arm, room, key]
                t["contacts"] += 1
                for k in study.rules.CONDITIONS:
                    t[k] += value[k]
                t["activated"] += int(value["fired"] > 0)
                t["qualified"] += int(value["met"] > 0)


def paired(x, base, ref):
    d = Counter()
    for k in (
        "lower",
        "finish",
        "first",
        "arrived",
        "selfSafe",
        "friends",
        "dead",
        "open",
    ):
        d[k + "Plus"] = max(0, x[k] - base[k])
        d[k + "Minus"] = max(0, base[k] - x[k])
        d[k + "Net"] = x[k] - ref[k]
    d["broadLow"] = x["lower"] - base["upper"]
    d["broadHigh"] = x["upper"] - base["lower"]
    d["higher"] = int(x["lower"] > base["lower"])
    d["lowerThanOff"] = int(x["lower"] < base["lower"])
    d["finishChange"] = int(x["finish"] != base["finish"])
    d["lifeChange"] = int(any(x[f] != base[f] for f in study.FIELDS))
    d["unchangedAfterUse"] = int(bool(x["firedStart"]) and x["lower"] == base["lower"])
    d["lifeOnlyAfterUse"] = d["unchangedAfterUse"] * d["lifeChange"]
    require(
        x["firedStart"]
        or x == base
        or all(
            x[k] == base[k]
            for k in ("lower", "upper", "finish", "arrived", "first", *study.FIELDS)
        ),
        "movement without trigger",
    )
    return d


def measure(rows):
    """Reruns never increase the weight of an opening, or of a subject with extra choices."""
    totals = defaultdict(Counter)
    rooms = defaultdict(Counter)
    for j, _seed, roster in rows:
        stats = {}
        for (tag, grid, arm), (scores, giants, ledger) in roster.items():
            exposure(ledger, rooms, tag, grid, arm)
            for n in REPEATS:
                row = study.field(scores, n)
                row.update(check_sites(ledger, "road", n))
                stats[tag, grid, arm, "road", n] = row
            for area, outcome in zip(study.AREAS[1:], giants, strict=True):
                outcome.update(check_sites(ledger, area, 1))
                stats[tag, grid, arm, area, 1] = outcome
        for (tag, g, arm, area, n), x in stats.items():
            diff = paired(
                x, stats[tag, g, "off", area, n], stats["reserve", g, "off", area, n]
            )
            for group in ("all", "a" if j < 286 else "b"):
                t = totals[tag, g, arm, area, n, group]
                t.update(x)
                t.update(diff)
    records = []
    keys = sorted(set().union(*(v.keys() for v in totals.values())))
    for (tag, g, arm, area, n, group), t in sorted(totals.items()):
        starts = t["starts"]
        require(
            starts == (572 if group == "all" else 286)
            and t["higher"] + t["lowerThanOff"]
            == t["firedStart"] - t["unchangedAfterUse"]
            and t["selfSafe"] + t["friends"] + t["open"] + t["dead"] == 4 * n * starts,
            "unmatched parties",
        )
        scale = (12 if area == "road" else 1) * n * starts
        require(
            0 <= t["lower"] <= t["upper"] <= scale
            and t["lower"]
            == (n * t["first"] + 9 * t["finish"] if area == "road" else t["finish"]),
            "lost contribution",
        )
        name = study.rules.CARDS[tag][0] if tag != "reserve" else "Ref"
        records.append(
            {
                "identity": name,
                "tag": tag,
                "grid": g,
                "arm": arm,
                "mission": area,
                "repeat": n,
                "batch": group,
                "scale": scale,
                **{k: t.get(k, "") for k in keys},
                "delta": t["lowerPlus"] - t["lowerMinus"],
                "rankEligible": False,
            }
        )
    events = [
        {
            "tag": tag,
            "grid": g,
            "arm": arm,
            "room": room,
            "effect": k,
            **d,
            "rankEligible": False,
        }
        for (tag, g, arm, room, k), d in sorted(rooms.items())
    ]
    return {"results": records, "activation": events}


def table(folder):
    return measure(study.read_all(folder))
