"""Independent mission endpoints. The same replacement is reused only in its own opening."""

from collections import Counter, defaultdict
from fractions import Fraction as F
from itertools import product

from . import choice_giant as giant
from . import choice_people as crew
from . import choice_reserve as reserve
from . import choice_review as review
from . import choice_station as post
from . import secure_checks as history
from .chain_catalog import require

ID = (crew.REF, *review.names)
RAW_FIELDS = (*giant.METRICS, *reserve.TRACE)
STATION = ("patrol", "arrived", "clear", "alliance", "delivery", "safe", "dead", "home", "slots")
TEMPLE = (
    "den",
    "mouth",
    "engine",
    "acquired",
    "pieceOut",
    "allOut",
    "arrived",
    "delivered",
    "returned",
    "crossed",
    "dead",
    "pending",
    "totalSlots",
)
SIGNALS = {"station": STATION, "giant": TEMPLE, "reserve": TEMPLE, "resume": TEMPLE}
METRICS = {"station": post.FIELDS, "giant": giant.METRICS, "reserve": RAW_FIELDS, "resume": giant.METRICS}
ARMS = {
    "station": post.SCENARIOS,
    "giant": giant.ARMS,
    "reserve": reserve.PLANS,
    "resume": tuple(x + "/" + q for x in reserve.PLANS for q in ("now", "wait", "continue")),
}
FIRST = {"station": "delivery", "giant": "delivered", "reserve": "delivered", "resume": "delivered"}


def facts(scene, q):
    fields = METRICS[scene]
    require(len(q) == len(fields) and all(type(x) is int and x >= 0 for x in q), "unknown event")
    v = dict(zip(fields, q, strict=True))
    if scene == "station":
        require(
            v["patrol"] <= 3
            and (v["dead"] | v["safe"]) <= 15
            and not v["safe"] & v["dead"]
            and v["delivery"] <= v["alliance"] <= v["clear"] <= v["arrived"] <= 1
            and v["home"] == v["spell"] + v["scroll"] <= v["arrived"]
            and not (v["home"] and v["clear"])
            and v["cost7"] <= 1
            and v["dust"] <= v["cost7"]
            and v["prayer"] + v["aura"] <= 1
            and v["nor"] >= v["delivery"]
            and v["pickup"] <= v["delivery"]
            and bool(v["carryRounds"]) == bool(v["delivery"]),
            "unconfirmed alliance",
        )
        v["dead"] = v["dead"].bit_count()
        v["safe"] = v["safe"].bit_count()
    else:
        giant.check(v)
        if scene == "reserve":
            require(
                v["gateUse"] + v["early"] <= v["hero7"] <= 1
                and v["ready"] <= v["engine"]
                and v["partyHeld"] >= v["held"]
                and v["gateUse"] == v["source"],
                "wrong seventh",
            )
    return v


def count(scene, records, schedule, modes, panels, tables, *, check=(), prior=None):
    subset = dict(check)
    require(
        len(subset) == len(check) and (not check or set(subset) == {s for s, _, _ in crew.cases("check")}),
        "incomplete checks",
    )
    wanted = set(product(ID, modes))
    index = defaultdict(Counter)
    crossings = defaultdict(Counter)
    paid = Counter()
    arms = ARMS[scene]
    result = FIRST[scene]
    for (s, seats, trio), (seed, rows) in zip(sorted(schedule), records, strict=True):
        require(
            seed == s and len(rows) == len(wanted) and {(k, m) for k, m, _ in rows} == wanted,
            "missing or shifted opening",
        )
        if seed in subset:
            require(subset.pop(seed) == rows, "unshared rerun changed decisions")
        b = seed // 10000
        if scene == "station":
            tables["openings"].append(
                {
                    "seed": s,
                    "subject": seats.index(0),
                    "seats": "".join(map(str, seats)),
                    "trio": "/".join(trio),
                }
            )
        baseline = {}
        for k, m, r in rows:
            if scene == "giant":
                r = dict(zip(arms, r, strict=True))
            require(r.keys() == set(arms), "missing comparison")
            observations = {}
            for arm, data in r.items():
                if scene == "reserve":
                    data, spell = data
                    require((not spell) == (not data[giant.METRICS.index("hero7")]), "unknown payer")
                    paid[k, m, b, arm, spell or "unused"] += 1
                v = facts(scene, data)
                observations[arm] = v
                index[k, arm, m, b].update(v)
                if scene == "reserve" and arm == "normal":
                    require(data[: len(giant.METRICS)] == prior[seed, k, m], "changed ordinary route")
            if scene == "giant":
                prior[seed, k, m] = r["ordinary"]
                require(
                    len(
                        {
                            tuple(
                                observations[x][field]
                                for field in ("den", "mouth", "engine", "entrySlots", "acquired")
                            )
                            for x in giant.EXIT
                        }
                    )
                    == 1,
                    "future choice changed earlier leg",
                )
            if scene == "station":
                require(
                    len({(x["arrived"], x["patrol"]) for x in observations.values()}) == 1,
                    "changed road before intervention",
                )
                require(
                    not observations["ordinary"]["dust"] and not observations["ordinary"]["prayer"],
                    "borrowed resource",
                )
            baseline[k, m] = observations
        for k, m in sorted(wanted):
            for arm in arms:
                current = baseline[k, m][arm]
                other = baseline[crew.REF, m][arm]
                old = baseline[k, m][arms[0]]
                v = crossings[k, m, b, arm]
                v.update(
                    pairs=1,
                    both=current[result] * other[result],
                    own=current[result] * (1 - other[result]),
                    reference=(1 - current[result]) * other[result],
                    neither=(1 - current[result]) * (1 - other[result]),
                    gained=current[result] * (1 - old[result]),
                    lost=(1 - current[result]) * old[result],
                )
    require(not subset, "orphaned checks")
    for (k, m, b, arm, spell), n in sorted(paid.items()):
        tables["seventh"].append({"path": k, "mode": m, "batch": b, "plan": arm, "spell": spell, "n": n})
    for (k, arm, m, b), r in sorted(index.items()):
        ref = index[crew.REF, arm, m, b]
        pair = crossings[k, m, b, arm]
        require(
            sum(pair[p] for p in ("both", "own", "reference", "neither")) == pair["pairs"] == 286
            and pair["own"] - pair["reference"] == r[result] - ref[result]
            and pair["gained"] - pair["lost"] == r[result] - index[k, arms[0], m, b][result],
            "unpaired mission result",
        )
        tables[scene].append(
            {
                "path": k,
                "mode": m,
                "batch": b,
                "plan": arm,
                **r,
                **{metric + "Net": r[metric] - ref[metric] for metric in SIGNALS[scene]},
                **pair,
            }
        )
    batches = sorted({seed // 10000 for seed, _, _ in schedule})
    require(len(batches) == 6, "wrong batch count")
    pairs = [(arms[0], t) for t in arms[1:]]
    if scene == "resume":
        pairs = [
            (p + "/" + a, p + "/" + b)
            for p in reserve.PLANS
            for a, b in (("now", "wait"), ("wait", "continue"))
        ] + [("normal/" + t, p + "/" + t) for p in reserve.PLANS[1:] for t in ("wait", "continue")]
    for j in range(3):
        history.direction(
            tables,
            "balance-" + scene + str(j),
            index,
            crew.REF,
            pairs,
            SIGNALS[scene],
            batches[2 * j : 2 * j + 2],
        )
    for m, arm, metric in product(sorted(modes), arms, SIGNALS[scene]):
        denom = {"patrol": 3, "dead": 4, "safe": 4, "crossed": 4, "pending": 4}.get(metric, 1)
        samples = [("all", batches), ("first", batches[:2]), ("new", batches[2:4]), ("confirm", batches[4:])]
        for sample, subset in samples:
            # Spending is a signed difference in counts per attempt, not a third objective.
            factor = 1 if metric in ("slots", "totalSlots") else 100
            values = {
                k: F(
                    factor
                    * sum(index[k, arm, m, b][metric] - index[crew.REF, arm, m, b][metric] for b in subset),
                    286 * denom * len(subset),
                )
                for k in review.names
            }
            review.point(tables, panels, review.label(sample, scene, "13", m, arm, 0, metric), values)
        if metric == result:
            by = {
                k: tuple(index[k, arm, m, b][metric] - index[crew.REF, arm, m, b][metric] for b in batches)
                for k in review.names
            }
            for kind in (*review.LABELS, "difference"):
                if kind == "difference":
                    paths = {
                        (a, c): tuple(x - y for x, y in zip(by[a], by[c], strict=True))
                        for a, c in product(panels["Bard"].paths, panels["Wizard"].paths)
                    }
                else:
                    paths = {(a, "Ref"): by[a] for a in panels[kind].paths}
                low = min(paths, key=lambda k: max(paths[k]))
                high = max(paths, key=lambda k: min(paths[k]))
                tables["robust"].append(
                    {
                        "scope": scene,
                        "mode": m,
                        "plan": arm,
                        "metric": metric,
                        "class": kind,
                        "repeats": int(max(paths[low]) < 0 < min(paths[high])),
                        "negative": " vs ".join(low),
                        "positive": " vs ".join(high),
                        "negativeVotes": "|".join(map(str, paths[low])),
                        "positiveVotes": "|".join(map(str, paths[high])),
                    }
                )


def extend(raw, again, alone, tables):
    from .choice_continue import FIELDS

    ledger = defaultdict(Counter)
    for (s, plans), (t, changed), (u, reference) in zip(raw, again, alone, strict=True):
        require(s == t == u, "missing restart")
        baseline = {(k, m): [a, b] for k, m, a, b in reference}
        changes = {(k, m, p): [a, b] for k, m, p, a, b in changed}
        require(len(changes) == len(changed) and len(baseline) == len(reference), "duplicate restart")
        board = []
        for k, m, arms in plans:
            status = {}
            for p, (obs, detail) in arms.items():
                start = obs[: len(giant.METRICS)]
                prior = facts("giant", start)
                wait = later = start
                summary = ledger[k, m, p, s // 10000]
                summary["n"] += 1
                if prior["mouth"] and not prior["engine"]:
                    counts, more = changes.pop((k, m, p))
                    if p == "normal":
                        require(baseline.pop((k, m)) == [counts, more], "different rescue")
                    result = facts("giant", more)
                    d = dict(zip(FIELDS, counts, strict=True))
                    require(
                        result["dead"] >= d["diedBefore"] == prior["dead"]
                        and result["mouthTurns"] == prior["mouthTurns"]
                        and result["totalSlots"] >= prior["totalSlots"]
                        and result["engine"] == d["shortHanded"] + d["resumeFour"] <= 1
                        and not (d["diedBefore"] and result["returned"]),
                        "unverified restart",
                    )
                    summary.update(d)
                    summary.update(
                        offers=1,
                        additional=result["delivered"],
                        afterRest=int(not d["diedBefore"]) * result["delivered"],
                        afterLoss=int(bool(d["diedBefore"])) * result["delivered"],
                    )
                    if not d["diedBefore"]:
                        wait = more
                    later = more
                for label_, values in zip(("now", "wait", "continue"), (start, wait, later), strict=True):
                    status[p + "/" + label_] = values
            board.append([k, m, status])
        require(not changes and not baseline, "unexpected recovery")
        yield s, board
    for (k, m, p, b), r in sorted(ledger.items()):
        require(r["n"] == 286 and r["afterRest"] + r["afterLoss"] == r["additional"], "changed base")
        tables["after"].append(
            {
                "path": k,
                "mode": m,
                "plan": p,
                "batch": b,
                **{x: r[x] for x in (*FIELDS, "n", "offers", "additional", "afterRest", "afterLoss")},
            }
        )
