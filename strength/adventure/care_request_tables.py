"""Use the original road openings. A gift is never a fresh sample or a separate score."""

from collections import Counter, defaultdict
from fractions import Fraction as F

from strength.adventure import den_reentry_report as late
from strength.adventure import mouth_report as earlier
from strength.adventure import turn_tables
from strength.adventure.chain_catalog import require
from strength.adventure.margin_review import LABELS, classify

FIELDS = (
    "cargo",
    "hostage",
    "openHostage",
    "openCargo",
    "safe",
    "selfSafe",
    "othersSafe",
    "unknown",
    "dead",
    "score",
)
FACTS = (
    "ask",
    "permission",
    "issued",
    "fight",
    "used",
    "fed",
    "ready",
    "acted",
    "lost",
    "noTurn",
    "interrupted",
    "moved",
    "unused",
    "hp",
)
CONDITIONS = ("same", "decline", "carry", "keep", "slow", "hostile", "here")
COMPARE = (
    ("decline", "same"),
    ("carry", "same"),
    ("carry", "keep"),
    ("carry", "slow"),
    ("hostile", "same"),
    ("here", "same"),
    ("here", "carry"),
    ("keep", "same"),
)
SEATS = ("full", "ref")


def weight(t):
    return turn_tables.dose(t["face"])


def identity(t):
    return tuple(str(t[k]) for k in ("level", "grid", "seed"))


def stats(t):
    return {f: int(t[f]) for f in (*FIELDS, *FACTS)}


def initial(rows):
    served = defaultdict(dict)
    for t in rows:
        key = (*identity(t), t["side"], str(t["face"]))
        require(t["trial"] not in served[key], "duplicate origin")
        served[key][t["trial"]] = t
    require(
        len(served) == 868 and all(set(q) == set(CONDITIONS) for q in served.values()),
        "first meeting incomplete",
    )
    teams = defaultdict(list)
    for key, q in served.items():
        a = q["same"]
        require(all(t["leaf"] == a["leaf"] for t in q.values()), "two originals")
        require(
            int(a["ask"]) == 0
            and all(int(t["ask"]) for label, t in q.items() if label != "same"),
            "missing request",
        )
        teams[key[:-1]].append(q)
    profiles = defaultdict(Counter)
    paired = defaultdict(list)
    flows = defaultdict(Counter)
    for q in earlier.rows("paired"):
        if q["batch"] != "main" or q["mode"] != "listen":
            continue
        key = identity(q)
        parts = (q["part"], "all")
        perSide = {}
        for seat in SEATS:
            children = teams.pop((*key, seat), [])
            require(sum(weight(x["same"]) for x in children) <= 1, "overweighted face")
            for condition in CONDITIONS:
                account = Counter({f: F(q[seat + "_" + f]) for f in FIELDS})
                for x in children:
                    z = x[condition]
                    old = x["same"]
                    w = weight(old)
                    account["eligible"] += w
                    account[z["reason"]] += w
                    for f in FIELDS:
                        account[f] += w * (int(z[f]) - int(old[f]))
                    for f in FACTS:
                        account[f] += w * int(z[f])
                    for scope in parts:
                        c = flows[key[0], key[1], scope, seat, condition]
                        c["n"] += w
                        for f, value in stats(z).items():
                            c[f] += w * value
                        for k in ("used", "issued", "fed"):
                            if int(z[k]):
                                c[k + "Delivered"] += w * int(z["hostage"])
                        c["upper"] += w * (z["place"] == "upper")
                        c["here"] += w * (z["place"] == "here")
                        c["foot"] += w * (z["place"] == "foot")
                        c["eitherChanged"] += w * (
                            z["life"] != old["life"]
                            or int(z["score"]) != int(old["score"])
                        )
                        if condition == "carry":
                            kept = x["keep"]
                            c["onlyGive"] += w * max(
                                0, int(z["hostage"]) - int(kept["hostage"])
                            )
                            c["onlyKeep"] += w * max(
                                0, int(kept["hostage"]) - int(z["hostage"])
                            )
                require(
                    all(account[f] >= 0 for f in FIELDS)
                    and account["score"]
                    == 75 * account["cargo"] + 25 * account["hostage"]
                    and account["safe"] + account["dead"] + account["unknown"] == 4
                    and account["selfSafe"] + account["othersSafe"] == account["safe"]
                    and account["fed"]
                    == account["ready"] + account["lost"] + account["noTurn"],
                    "broken overlay",
                )
                account["n"] = 1
                for scope in parts:
                    profiles[key[0], key[1], scope, seat, condition].update(account)
                perSide[seat, condition] = account
        for a, b in COMPARE:
            diff = tuple(perSide[s, a]["score"] - perSide[s, b]["score"] for s in SEATS)
            for scope in parts:
                paired[key[0], key[1], scope, a, b].append(diff)
    require(not teams, "orphaned parents")
    totals = []
    subsets = []
    changes = []
    for (l, g, p, s, m), v in sorted(profiles.items()):
        require(v["n"] == (512 if p == "all" else 256), "incorrect party count")
        common = {"level": l, "grid": g, "part": p, "side": s, "trial": m}
        totals.append(
            common
            | {"average": v["score"] / v["n"]}
            | turn_tables.counts(
                v, ("n", "eligible", "spent", "no-cleric", *FIELDS, *FACTS)
            )
        )
        flow = flows[l, g, p, s, m]
        subsets.append(
            common
            | turn_tables.counts(
                flow,
                (
                    "n",
                    *FIELDS,
                    *FACTS,
                    "upper",
                    "here",
                    "foot",
                    "issuedDelivered",
                    "usedDelivered",
                    "fedDelivered",
                    "eitherChanged",
                    "onlyGive",
                    "onlyKeep",
                ),
            )
        )
    for (l, g, p, a, b), vals in sorted(paired.items()):
        n = len(vals)
        dx = sum(x for x, _ in vals) / n
        dy = sum(y for _, y in vals) / n
        effect = [x - y for x, y in vals]
        require(
            n == (512 if p == "all" else 256) and sum(effect) / n == dx - dy,
            "wrong difference",
        )
        changes.append(
            {
                "level": l,
                "grid": g,
                "part": p,
                "trial": a,
                "other": b,
                "n": n,
                "team": dx,
                "sub": dy,
                "net": dx - dy,
                "low": (sum(effect) - max(effect)) / (n - 1),
                "high": (sum(effect) - min(effect)) / (n - 1),
                "affected": sum(v != 0 for v in effect),
                "direction": classify((dx, dx), (dy, dy)),
                **{
                    s + "_" + k: profiles[l, g, p, s, a][k] - profiles[l, g, p, s, b][k]
                    for s in SEATS
                    for k in FIELDS[:-1]
                },
            }
        )
    history = late.rows("history")
    for a, b in COMPARE:
        group = Counter(
            t["direction"]
            for t in changes
            if t["trial"] == a and t["other"] == b and t["part"] != "all"
        )
        history.append(
            {
                "scope": "care/" + a + "-" + b,
                "n": sum(group.values()),
                **turn_tables.counts(group, LABELS),
            }
        )
    return {
        "totals": totals,
        "delta": changes,
        "triggered": subsets,
        "history": history,
    }


def later(rows):
    groups = defaultdict(Counter)
    for t in rows:
        k = t["reason"], t["visit"], t["trial"]
        b = groups[k]
        b["n"] += 1
        for name in (
            *FACTS,
            "hostage",
            "openHostage",
            "safe",
            "unknown",
            "dead",
            "meeting",
            "committed",
            "share",
        ):
            b[name] += int(t[name])
        b["newDead"] += int(t["dead"]) - 1
        b["current"] += int(t["place"] == "here")
        b["awakeAfter"] += int(
            int(t["ready"])
            and t["life"][("wizard", "cleric", "warlock", "rogue").index(t["patient"])]
            == "V"
        )
    return [
        {
            "reason": reason,
            "visit": m,
            "trial": a,
            **turn_tables.counts(
                c,
                (
                    "n",
                    "meeting",
                    *FACTS,
                    "current",
                    "share",
                    "committed",
                    "awakeAfter",
                    "hostage",
                    "openHostage",
                    "safe",
                    "newDead",
                    "unknown",
                ),
            ),
        }
        for (reason, m, a), c in sorted(groups.items())
    ]


def drops(rows, review):
    base = {(t["leaf"], t["trial"]): t for t in rows}
    changed = {}
    for x in review:
        k = x["leaf"], x["trial"]
        require(k not in changed and (k[0], x["parent"]) in base, "repeated fall")
        changed[k] = x
    effects = defaultdict(Counter)
    for (leaf, a), v in base.items():
        if a != "same":
            continue
        w = weight(v)
        post = base[leaf, "here"]
        conservative = changed.get((leaf, "six-same"), v)
        after = changed.get((leaf, "six-here"), post)
        passive = changed.get((leaf, "shadow-here"), post)
        for lhs, rhs, pair in (
            (post, v, "here-same"),
            (after, conservative, "here6-same6"),
            (passive, v, "fixed-same"),
            (conservative, v, "six-three"),
            (after, post, "healed-six-three"),
            (post, passive, "risk-change"),
        ):
            key = str(v["level"]), v["grid"], v["side"], pair
            stats = effects[key]
            stats["eligible"] += w
            for k in FIELDS:
                stats[k] += w * (int(lhs[k]) - int(rhs[k]))
            stats["affected"] += w * int(
                lhs["life"] != rhs["life"] or lhs["score"] != rhs["score"]
            )
            stats["changed"] += w * int(
                bool(int(lhs.get("changed", 0)) or int(rhs.get("changed", 0)))
            )
    return [
        {
            "level": l,
            "grid": g,
            "side": s,
            "comparison": k,
            **turn_tables.counts(t, ("eligible", "changed", "affected", *FIELDS)),
            "averageDelta": t["score"] / 512,
        }
        for (l, g, s, k), t in sorted(effects.items())
    ]
