"""Check what actually distinguishes parties at a declared 25/75 split.
Keep the unobserved outcomes explicit. This is not a recalibration formula.
"""

import json
import lzma
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from itertools import combinations
from pathlib import Path

from strength.adventure import intervention_results as earlier
from strength.adventure import stages_report as history
from strength.adventure import volunteer_balance as crew
from strength.adventure import volunteer_outcomes as vault
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

if __package__:
    from . import all_arrivals as repeats
else:
    import all_arrivals as repeats

PUBLIC = ROOT / "docs/work-notes/station-influence-20261226"
TAPE = "contacts.jsonl.xz"
FIELDS = ("n", "first", "arrived", "finish", "dead", "saved", "open")
CHAIN = ("core", "reserve", "subclass", "all")
WEIGHTS = (0, 5, 10, 25, 50)


def pairings(names):
    require(
        len(names) == 41 and names[0] == "Ref" and len(set(names.values())) == 40,
        "different roster",
    )
    core = range(1, 14)
    base = {names[i]: i for i in core}
    children = [(i, base[names[i].split("/")[0]]) for i in range(14, 31)]
    return {
        "core": list(combinations(core, 2)),
        "reserve": [(i, 0) for i in core],
        "subclass": children,
        "all": list(combinations(range(1, 41), 2)),
    }


def dispersion(metrics, pairs, n, pct):
    require(n in repeats.STEPS and pct in WEIGHTS, "unregistered test")
    s, h = 0, 0
    stats = Counter()
    for a, b in pairs:
        delta = (metrics[a]["first"] - metrics[b]["first"]) * n
        end = metrics[a]["finish"] - metrics[b]["finish"]
        x = pct * delta
        y = (100 - pct) * 3 * end
        s += abs(delta)
        h += abs(end)
        stats.update(
            roadLarger=int(abs(x) > abs(y)),
            stationLarger=int(abs(y) > abs(x)),
            equal=int(abs(x) == abs(y)),
            opposite=int(x * y < 0),
            reversesRoad=int(x * (x + y) < 0),
            reversesStation=int(y * (x + y) < 0),
            stationTie=int(end == 0),
            roadTie=int(delta == 0),
        )
    scale = pct * s + (100 - pct) * 3 * h
    require(
        stats["roadLarger"] + stats["stationLarger"] + stats["equal"] == len(pairs),
        "missing contrast",
    )
    return {
        "pairs": len(pairs),
        "rescueDifference": s,
        "deliveryDifference": h,
        **stats,
        "confirmedRescueShare": F(pct * s, scale) if scale else "",
        "equalMagnitudeAt": F(3 * h, s + 3 * h) if s + 3 * h else "",
    }


def encounter_costs():
    """Printed opponents before injury, allies or timing. No converted ratings."""
    from strength.adventure import fort_units
    from strength.adventure.chain_catalog import read

    src = "book/book-xdmg.json"
    band = read(
        src, "/bookData/0/data/3/entries/6/entries/8/entries/3/entries/2/entries/1"
    )
    row = band["rows"][12]
    require(row == ["13", "2,600", "4,200", "5,400"], "different level")
    high = int(row[-1].replace(",", ""))
    xp = {6: 2300, 8: 3900, 9: 5000, 14: 11500, 16: 15000, 18: 20000}
    names = {
        "abveku": "Abveku",
        "glabrezu-a": "Glabrezu",
        "glabrezu-b": "Glabrezu",
        "Garos": "Berserker Commander",
        "Omina": "Mage",
        "marilith-a": "Marilith",
        "marilith-b": "Marilith",
        "rendelith": "Rendelith",
    }
    records = []
    for key, units in (
        ("trail", ("abveku", "glabrezu-a", "glabrezu-b")),
        *history.play.book.DANGERS.items(),
    ):
        value = 0
        for ident in units:
            edition = "aud" if ident in ("abveku", "rendelith") else "xmm"
            monster = read(
                f"bestiary/bestiary-{edition}.json",
                "/monster/" + str(fort_units.MONSTERS[ident]),
            )
            require(monster["name"] == names[ident], "other opponent")
            value += xp[int(monster["cr"])]
        records.append(
            {
                "place": key,
                "nominalXP": value,
                "four": 4 * high,
                "five": 5 * high,
                "six": 6 * high,
                "listed": " / ".join(names[n] for n in units),
                "rankEligible": False,
            }
        )
    return records


def read_passage(file):
    groups = defaultdict(Counter)
    seeds = defaultdict(set)
    with lzma.open(file) as tape:
        for j, c, requests in repeats.roles.inputs():
            seed, posts = json.loads(next(tape))
            require(seed == c[0], "changed wave")
            pending = {(i, h, g): values for i, h, g, values in posts}
            require(len(posts) == len(pending), "same person twice")
            for entry in requests:
                i, h, g = entry[:3]
                status, body, execution = entry[4], entry[5], entry[8]
                seat = c[1].index(0)
                z = history.assess(status, body, seat)
                expected = z["arrived"]
                require(expected == int(execution is not None), "arrival lost")
                if expected:
                    sequence = pending.pop((i, h, g))
                    require(
                        len(sequence) == repeats.STEPS[-1]
                        and encode(sequence[0][1]) == encode(body)
                        and len(sequence[0][0]) == 64
                        and all(x[0] == sequence[0][0] for x in sequence),
                        "changed entry",
                    )
                    metrics = []
                    for _, detail, hand, _watch in sequence:
                        now = history.assess(status, detail, seat)
                        require(
                            now["arrived"]
                            and now["first"] == z["first"]
                            and now["finish"] == int(bool(hand))
                            and now["saved"] + now["dead"] + now["open"] == 4,
                            "wrong outcome",
                        )
                        metrics.append(now)
                else:
                    metrics = [z] * repeats.STEPS[-1]
                base = Counter(
                    n=1,
                    first=z["first"],
                    arrived=z["arrived"],
                    unconfirmed=z["unresolved"],
                )
                by_step = Counter()
                for times, state in enumerate(metrics, 1):
                    for k in ("finish", "dead", "saved", "open"):
                        by_step[k] += state[k]
                    if times in repeats.STEPS:
                        for label in ("all", "a" if j < 286 else "b"):
                            key = (g, label, times, i)
                            groups[key].update(base)
                            groups[key].update(by_step)
                            if by_step["finish"]:
                                seeds[key].add(seed)
            require(not pending, "supplemental route")
        require(not tape.read(1), "extra cohort")
    return groups, seeds


def giant_bindings(names):
    sealed = data(crew.SITE / "rotation.csv")
    for i, (witness, (seed, order, trio)) in enumerate(
        zip(sealed, repeats.roles.engine.play.model.fresh(), strict=True)
    ):
        require(
            int(witness["ordinal"]) == i
            and int(witness["seed"]) == seed
            and int(witness["seat"]) == order.index(0)
            and witness["party"] == "/".join(trio)
            and witness["order"] == "".join(map(str, order)),
            "different team",
        )
    actors = data(crew.PUBLIC / "parties.csv")
    require({int(x["index"]): x["identity"] for x in actors} == names, "unpaired roles")
    posts = defaultdict(dict)
    for t in data(vault.PUBLIC / "steps.csv.gz"):
        if t["scope"] != "panel":
            continue
        k = t["grid"], t["batch"], t["case"]
        i = int(t["index"])
        require(
            t["wave"] == "confirmation"
            and i not in posts[k]
            and int(t["n"]) == (572 if t["batch"] == "all" else 286)
            and 0 <= int(t["delivered"]) <= int(t["acquired"]) <= int(t["n"]),
            "changed denominator",
        )
        posts[k][i] = int(t["acquired"]), int(t["delivered"])
    require(
        len(posts) == 12 and all(set(x) == set(names) for x in posts.values()),
        "partial comparison",
    )
    return posts


def compare_days(one, other, pairs, n, pct, acquisition):
    """Compare magnitudes and signed order. Retain ties in the denominator."""
    a = b = c = d = 0
    t = Counter()
    for i, j in pairs:
        trail = n * (one[i]["first"] - one[j]["first"]) * pct
        alliance = 3 * (100 - pct) * (one[i]["finish"] - one[j]["finish"])
        taken = 3 * n * acquisition * (other[i][0] - other[j][0])
        back = 3 * n * (100 - acquisition) * (other[i][1] - other[j][1])
        militia = trail + alliance
        giant = taken + back
        a += abs(trail)
        b += abs(alliance)
        c += abs(taken)
        d += abs(back)
        t.update(
            giantLarger=int(abs(giant) > abs(militia)),
            militiaLarger=int(abs(giant) < abs(militia)),
            even=int(abs(giant) == abs(militia)),
            militiaSpread=abs(militia),
            giantSpread=abs(giant),
            contrary=int(giant * militia < 0),
            againstGiant=int(giant * (giant + militia) < 0),
            combinedTie=int(giant + militia == 0),
            changesFromDelivery=int(
                (giant + militia)
                * (giant + 300 * (one[i]["finish"] - one[j]["finish"]))
                < 0
            ),
        )
    total = a + b + c + d
    gross = t["militiaSpread"] + t["giantSpread"]
    require(
        total >= gross > 0
        and t["giantLarger"] + t["militiaLarger"] + t["even"] == len(pairs),
        "incorrect unit",
    )
    return {
        "pairs": len(pairs),
        "road": F(a, total),
        "station": F(b, total),
        "piece": F(c, total),
        "delivery": F(d, total),
        "giantDays": F(t["giantSpread"], gross),
        **t,
    }


def compute(folder):
    basis = {
        (v["grid"], v["batch"], int(v["index"])): v
        for v in data(earlier.PUBLIC / "day.csv")
        if v["arm"] == "ground"
    }
    names = {
        i: v["identity"]
        for (g, b, i), v in basis.items()
        if g == "square" and b == "all"
    }
    pairs = pairings(names)
    days = []
    comparisons = giant_bindings(names)
    group, seeds = read_passage(folder / TAPE)
    raw = []
    chart = []
    contacts = []

    def add(g, b, n, arm, points):
        for scope, choices in pairs.items():
            for w in WEIGHTS:
                if scope == "core" or (n == 8 and b == "all" and w == 25):
                    for mode in ("same", "fast"):
                        for pc in (0, 25):
                            days.append(
                                dict(
                                    grid=g,
                                    batch=b,
                                    repeat=n,
                                    condition=arm,
                                    scope=scope,
                                    nominal=w,
                                    colossus=mode,
                                    acquisition=pc,
                                    **compare_days(
                                        points,
                                        comparisons[g, b, mode],
                                        choices,
                                        n,
                                        w,
                                        pc,
                                    ),
                                    rankEligible=False,
                                )
                            )
                chart.append(
                    dict(
                        grid=g,
                        batch=b,
                        repeat=n,
                        condition=arm,
                        scope=scope,
                        nominal=w,
                        **dispersion(points, choices, n, w),
                        rankEligible=False,
                    )
                )

    for g in ("square", "alternating"):
        for b in ("a", "b", "all"):
            for n in repeats.STEPS:
                points = {}
                witnesses = set()
                for i in range(41):
                    k = g, b, n, i
                    v = group.pop(k)
                    start = basis[g, b, i]
                    require(
                        all(v[t] == int(start[t]) for t in ("n", "first", "arrived"))
                        and v["saved"] + v["dead"] + v["open"] == 4 * n * v["n"]
                        and (n != 1 or all(v[t] == int(start[t]) for t in FIELDS))
                        and v["finish"] <= v["arrived"] * n,
                        "different measured cell",
                    )
                    points[i] = v
                    ref = points[0]
                    if 1 <= i <= 13:
                        witnesses.update(seeds[k])
                    raw.append(
                        {
                            "grid": g,
                            "batch": b,
                            "repeat": n,
                            "index": i,
                            "identity": names[i],
                            "n": v["n"],
                            "first": v["first"],
                            "pendingRescue": v["unconfirmed"],
                            "arrived": v["arrived"],
                            "delivered": v["finish"],
                            "starts": len(seeds[k]),
                            "rescueNet": (v["first"] - ref["first"]) * n,
                            "deliveryNet": 9 * (v["finish"] - ref["finish"]),
                            "scale": v["n"] * n * 12,
                            "dead": v["dead"],
                            "saved": v["saved"],
                            "stillOpen": v["open"],
                            "rankEligible": False,
                        }
                    )
                totals = {k: sum(points[i][k] for i in range(1, 14)) for k in FIELDS}
                contacts.append(
                    dict(
                        grid=g,
                        batch=b,
                        repeat=n,
                        **totals,
                        entries=totals["arrived"] * n,
                        witnessCount=len(witnesses),
                        rankEligible=False,
                    )
                )
                add(g, b, n, "respond", points)
    require(not group, "missed score")
    comparison = defaultdict(dict)
    for t in data(history.OUTPUT / "groups.csv"):
        if t["arm"] not in ("stand", "defend"):
            continue
        ix = int(t["index"])
        comparison[t["grid"], t["batch"], t["arm"]][ix] = {
            k: int(t[k]) for k in ("first", "finish")
        }
    require(
        len(comparison) == 12 and all(len(v) == 41 for v in comparison.values()),
        "not a complete control",
    )
    for (g, b, policy), q in sorted(comparison.items()):
        add(g, b, 1, policy, q)
    return {
        "panel": raw,
        "core": contacts,
        "sensitivity": chart,
        "days": days,
        "opposition": encounter_costs(),
    }


def meta(folder):
    return {
        "rankEligible": False,
        "pilot": repeats.stamp(),
        "validator": sha(Path(__file__).read_bytes()),
        "raw": sha((folder / TAPE).read_bytes()),
        "inputs": [
            sha((x / p).read_bytes())
            for x, p in (
                (history.OUTPUT, "groups.csv"),
                (earlier.PUBLIC, "day.csv"),
                (vault.PUBLIC, "steps.csv.gz"),
                (crew.SITE, "rotation.csv"),
                (crew.PUBLIC, "parties.csv"),
            )
        ],
    }


def publish(src, out):
    require(
        not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve())
        and (src / "inputs.txt").read_bytes() == encode(repeats.stamp()),
        "wrong programme",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=4) as f:
        for j in range(572):
            f.write((src / f"{j}.json").read_bytes() + b"\n")
    items = compute(out)
    (out / "evidence.json").write_bytes(
        encode(meta(out) | {"tables": [save(out, k, v) for k, v in items.items()]})
        + b"\n"
    )


def verify(out=PUBLIC):
    state = json.loads((out / "evidence.json").read_bytes())
    tables = state.pop("tables")
    require(encode(state) == encode(meta(out)), "source mismatch")
    for (k, v), (name, n, pin) in zip(compute(out).items(), tables, strict=True):
        require(
            name == k + ".csv"
            and len(v) == n
            and sha((out / name).read_bytes()) == pin
            and data(out / name) == [{s: str(q) for s, q in z.items()} for z in v],
            "changed ending",
        )
    return sum(z[1] for z in tables)


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        publish(*args)
    else:
        print(verify(*args))
