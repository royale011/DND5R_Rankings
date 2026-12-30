"""Each roll has one vote. Pool decisions across the original roads, never over paths."""

from collections import Counter, defaultdict
from fractions import Fraction as F
from itertools import product

from . import fork_collect as collect
from .chain_catalog import require
from .margin_review import LABELS, classify

f = collect.f
BEHAVIOR = ("split", "wait", "together", "team")
CONDITIONS = ("continue", "pause")
RULES = ("mean", "roll")
SEATS = f.SIDES
STAT = (
    "cargo",
    "hostage",
    "den",
    "chief",
    "scores",
    "village",
    "subject",
    "partners",
    "deaths",
    "subjectDead",
    "unknown",
    "all",
    "none",
    "together",
    "postDown",
    "postDeaths",
    "called",
    "rejoined",
    "alone",
    "carry",
    "camp",
    "slot",
    "pact",
    "dice",
    "lostLater",
)
OUTCOMES = (
    "road",
    "back",
    "down",
    "dead-party-member",
    "post-limit",
    "west",
    "den",
    "talk",
    "return",
    "chief",
    "village",
    "outside",
)


def uid(r):
    return (r["arm"], r["case"], r["side"], r["level"], r["grid"], r["seed"], r["face"])


def alternate(choice, policy):
    if choice in ("deliver", "lost") or policy == "together":
        return "together"
    return policy if choice in f.PEOPLE else "local"


def groups(data, breaks):
    keyed = {uid(r): r for r in data}
    delta = {uid(r): r for r in breaks}
    require(
        len(keyed) == len(data) and len(delta) == len(breaks) and delta.keys() <= keyed.keys(),
        "nonunique observations",
    )
    by_event = defaultdict(dict)
    for k, r in keyed.items():
        by_event[k[:-1]][k[-1]] = r
        if k in delta:
            require(delta[k]["basis"] == r["trace"], "other path")
    for options in by_event.values():
        require(
            (set(options) == {0} or set(options) == {1, 2, 3, 4})
            and len({r["roll"] for r in options.values()}) == 1,
            "die weight",
        )
    rows = {}
    for case, level, grid0 in product(f.APPROACH, (1, 2), f.MODES):
        roster = {
            s: {j: r for (t, l, j, g), r in f.roads().items() if (t, l, g) == (s, level, grid0)}
            for s in SEATS
        }
        require(
            roster["full"].keys() == roster["ref"].keys() and len(roster["full"]) == 64, "partial enrollment"
        )
        for policy, rest, mode in product(BEHAVIOR, CONDITIONS, RULES):
            teams = {}
            for s in SEATS:
                team = {}
                for j, choice in roster[s].items():
                    arm = alternate(choice["regular"], policy)
                    key = (arm, case, s, level, grid0, j)
                    opts = by_event[key]
                    selected = next(iter(opts.values()))["roll"]
                    die = [selected] if not selected or mode == "roll" else [1, 2, 3, 4]
                    team[j] = [delta.get((*key, i), opts[i]) if rest == "pause" else opts[i] for i in die]
                    require(
                        all(
                            r["regular"] == choice["regular"] and r["source"] == choice["source"]
                            for r in team[j]
                        ),
                        "another road",
                    )
                teams[s] = team
            rows[case, level, grid0, policy, rest, mode] = teams
    return rows


def same_face(a, b):
    # If only one side triggers, the other keeps its actual branch.
    for seed in a:
        left, right = a[seed], b[seed]
        for i in range(max(len(left), len(right))):
            x, y = left[i % len(left)], right[i % len(right)]
            require(
                (not x["face"] or not y["face"] or x["face"] == y["face"]) and x["seed"] == y["seed"],
                "different d4",
            )
            yield x, y, 4 // max(len(left), len(right))


def total(team):
    tally = Counter()
    for episode in team.values():
        weight = 4 // len(episode)
        for r in episode:
            for k in STAT:
                tally[k] += r[k] * weight
            tally["end_" + r["status"]] += weight
            tally["unsettled"] += weight * (75 * (1 - r["cargo"]) + 25 * (1 - r["hostage"] - r["guideDead"]))
            tally["driverSafe"] += weight * int(
                bool(r["driver"]) and r["life"][collect.audit.PEOPLE.index(r["driver"])] == "V"
            )
            tally["driverLost"] += weight * int(
                bool(r["driver"]) and r["life"][collect.audit.PEOPLE.index(r["driver"])] == "D"
            )
    require(sum(tally["end_" + s] for s in OUTCOMES) == 4 * len(team), "unknown stop")
    return {
        k: F(tally[k], 4)
        for k in (*STAT, "unsettled", "driverSafe", "driverLost", *["end_" + a for a in OUTCOMES])
    }


def panel(teams):
    full, ref = (total(teams[s]) for s in SEATS)
    n = len(teams["full"])
    gap = (full["scores"] - ref["scores"]) / n
    out = {
        "n": n,
        "gap": gap,
        "freight": 75 * (full["cargo"] - ref["cargo"]) / n,
        "rescue": 25 * (full["hostage"] - ref["hostage"]) / n,
        "lower": gap - ref["unsettled"] / n,
        "upper": gap + full["unsettled"] / n,
    }
    for key, a in (("full", full), ("ref", ref)):
        out[key + "Score"] = a["scores"] / n
        out.update({key + "_" + n: v for n, v in a.items()})
    return out


def transition(a, b):
    steps = Counter()
    for x, y, w in same_face(a, b):
        for i, (u, v) in enumerate(zip(x["life"], y["life"], strict=True)):
            steps[u + v] += w
            if i == 0:
                steps["own" + u + v] += w
        for k in ("cargo", "hostage", "den", "chief", "village", "deaths"):
            steps[k + "Gain"] += w * max(0, y[k] - x[k])
            steps[k + "Loss"] += w * max(0, x[k] - y[k])
        if x["deaths"] != y["deaths"]:
            bucket = (
                "bothReached"
                if x["chief"] and y["chief"]
                else "laterOnly"
                if y["chief"]
                else "earlierOnly"
                if x["chief"]
                else "neither"
            )
            steps[bucket] += w * (y["deaths"] - x["deaths"])
    fields = [p + u + v for p, u, v in product(("", "own"), "VD?", "VD?")]
    fields.extend(
        k + s for k, s in product(("cargo", "hostage", "den", "chief", "village", "deaths"), ("Gain", "Loss"))
    )
    fields.extend(("bothReached", "laterOnly", "earlierOnly", "neither"))
    return {k.replace("?", "U"): F(steps[k], 4) for k in fields}


def extract(pair, keys):
    return {s: {k: pair[s][k] for k in keys} for s in SEATS}


def membership(teams):
    return [k for k in teams["full"] if all(t[k][0]["regular"] in f.PEOPLE for t in teams.values())]


def tables(data, changes):
    groups0 = groups(data, changes)
    panels = []
    shifts = []
    shared = []
    track = []
    moves = []
    counts = Counter()
    for (case, l, m, p, c, die), pair in groups0.items():
        key = {"case": case, "level": l, "grid": m, "policy": p, "condition": c, "die": die}
        panels.append(key | panel(pair))
        common = membership(pair)
        shared.append(key | panel(extract(pair, common)))
        if die == "mean":
            for seed in pair["full"]:
                f0, r0 = (pair[s][seed] for s in SEATS)
                track.append(
                    key
                    | dict(
                        seed=seed,
                        source=f0[0]["source"],
                        both=int(seed in common),
                        **{
                            s + "_" + k: F(sum(x[k] for x in team), len(team))
                            for s, team in (("full", f0), ("ref", r0))
                            for k in ("cargo", "hostage", "village", "deaths", "unknown")
                        },
                    )
                )
        comparisons = []
        if c == "pause":
            comparisons.append(("stop", p, "continue"))
        if p != "split":
            comparisons.append(("policy", "split", c))
        for test, against, condition in comparisons:
            before = groups0[case, l, m, against, condition, die]
            if die == "mean":
                for seat in SEATS:
                    moves.append(key | {"test": test, "side": seat} | transition(before[seat], pair[seat]))
            for part in ("both", *f.earlier.I.BLOCKS):
                ids = [j for j, r in pair["full"].items() if part == "both" or r[0]["source"] == part]
                diffs = []
                for s in SEATS:
                    diffs.append(
                        F(
                            sum(
                                w * (y["scores"] - x["scores"])
                                for x, y, w in same_face(before[s], pair[s])
                                if y["seed"] in ids
                            ),
                            4 * len(ids),
                        )
                    )
                x, y = diffs
                label = classify((x, x), (y, y))
                if part != "both" and die == "mean":
                    counts[label] += 1
                shifts.append(
                    key
                    | {
                        "test": test,
                        "prior": against,
                        "priorCondition": condition,
                        "source": part,
                        "n": len(ids),
                        "own": x,
                        "ref": y,
                        "gap": x - y,
                        "direction": label,
                    }
                )
    history = collect.previous.read(collect.previous.PUBLIC / "history.csv") + [
        {"scope": "fork-confirmed-d4", "n": sum(counts.values()), **{k: counts[k] for k in LABELS}}
    ]
    return {
        "summary": panels,
        "paired": shared,
        "transitions": moves,
        "contrasts": shifts,
        "history": history,
        "matched": track,
    }
