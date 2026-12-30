"""Keep repeated initiatives, conditional tests and 64-road estimates distinct."""

from collections import Counter, defaultdict
from fractions import Fraction as F
from itertools import product

from . import custody_pool as pool
from . import duty_report as prior
from . import duty_totals as old
from . import fork_audit as fa
from . import responder_verify as v
from .chain_catalog import require
from .margin_review import LABELS, classify
from .validation import digest

PLANS = ("split", "wait", "together", "team")
CURRENT = ("quiet", *pool.ARMS)
COUNTS = (
    "cargo",
    "hostage",
    "village",
    "dead",
    "uncertain",
    "selfAlive",
    "selfDead",
    "party",
    "hitWindow",
    "possible",
    "acted",
    "halted",
    "all",
    "danger",
    "attempted",
    "attacks",
    "connected",
    "deadTarget",
    "delay",
    "crossing",
    "bodyFees",
    "alternate",
    "transport",
    "unfinished",
    "noDriver",
)


def key(g, x):
    q = x["q"]
    face = (v.wave(x)["asked"] or 0) if x["contact"] else 0
    return {
        "arm": g[0],
        "case": g[1],
        "side": g[2],
        "level": g[3],
        "grid": q["grid"],
        "seed": q["seed"],
        "face": face,
    }


def results(g, x):
    site = v.op(x) if x["contact"] else {}
    life = fa.status(x)
    windows = site.get("interruptions", [])
    first = windows[0] if windows else {}
    b = first.get("body", [])
    injured = {m["id"] for m in b if not m["dead"]}
    threats = first.get("threats", [])
    urgent = [r for r in threats if any(t["id"] in injured for t in r["near"])]
    officers = first.get("guards", [])
    orders = first.get("orders", [])
    calls = set(first.get("called", []))
    events = [s for h in windows for s in h["turns"] if not s["called"]]
    paths = site.get("crossings", [])
    charged = sum(t.get("body", False) for m in paths for t in m["path"])
    late = sum(len(h["orders"]) for h in windows)
    return key(g, x) | {
        "mode": x["q"].get("custody", "prior"),
        "life": life,
        "cargo": int(bool(x["cargo"])),
        "hostage": int(x["delivered"]),
        "village": life.count("V"),
        "dead": life.count("D"),
        "uncertain": life.count("?"),
        "selfAlive": int(life[0] == "V"),
        "selfDead": int(life[0] == "D"),
        "party": int(life == "VVVV"),
        "hitWindow": int(bool(windows)),
        "possible": int(bool(officers)),
        "acted": int(bool(orders)),
        "halted": int(bool(calls)),
        "all": int(bool(threats) and len(calls) == len(threats)),
        "danger": int(bool(urgent)),
        "attempted": late,
        "attacks": len(events),
        "connected": sum(t["hit"] and not t["before"]["dead"] for t in events),
        "deadTarget": sum(t["before"]["dead"] for t in events),
        "delay": sum(order["cost"] for h in windows for order in h["orders"]),
        "crossing": int(bool(paths)),
        "bodyFees": charged,
        "alternate": int(bool(site.get("corners"))),
        "transport": int(bool(site.get("extract"))),
        "unfinished": int(bool(site) and not site["stop"]),
        "noDriver": int(bool(x["q"]["route"] == "split" and not x["meeting"])),
        "stop": site.get("stop") or ("limit" if site else "road"),
        "final": fa.outcome(x),
        "cut": x["cut"],
        "turns": len(windows),
        "moved": sum(bool(g.get("move")) for t in windows for g in t["guards"]),
        "firstAt": first.get("at"),
        "firstBy": first.get("by"),
        "firstN": len(threats),
        "firstLive": len(urgent),
        "prefix": first.get("prefix"),
        "basis": digest(x["q"]),
        "trace": digest(x),
    }


def oldrows():
    days = old.base()
    gear = old.index(prior.read_table(prior.PUBLIC / "gear.csv.gz"))
    for k, r in gear.items():
        require(r["basis"] == days[k]["trace"], "no matching old equipment record")
        days[k].update(cargo=int(r["cargo"]), hostage=int(r["hostage"]), life=r["life"])
    return days


def aggregate(records):
    # One record per actual d4 face and condition. The d4 can have become
    # relevant on only one side, and the old and new d4 sets may differ.
    days = oldrows()
    seats = defaultdict(dict)
    tags = defaultdict(dict)
    for row in records:
        k = old.address(row)
        mode = row["mode"]
        require(mode in CURRENT and mode not in seats[k], "duplicate execution")
        seats[k][mode] = row
        tags[k[:-1]][k[-1]] = k
    require(tags.keys() == {k[:-1] for k in days if k[0] != "night"}, "omitted route")
    for faces in tags.values():
        require(set(faces) in ({0}, {1, 2, 3, 4}), "partial investigator die")
        for k in faces.values():
            group = seats[k]
            require(
                set(group)
                == (set(CURRENT) if int(group["quiet"]["hitWindow"]) else {"quiet"}),
                "missing response",
            )
            for r in group.values():
                require(
                    r["life"].count("D") == int(r["dead"]) and len(r["life"]) == 4,
                    "wrong casualties",
                )

    def total(matches, mode):
        scores = Counter()
        for pairs in matches.values():
            sample = tags[next(iter(pairs.values()))[:-1]]
            for k in sample.values():
                group = seats[k]
                r = group.get(mode, group["quiet"])
                for name in COUNTS:
                    scores[name] += F(int(r[name]), len(sample))
        require(
            scores["village"] + scores["dead"] + scores["uncertain"]
            == 4 * len(matches),
            "lost slot",
        )
        scores["teamDead"] = scores["dead"] - scores["selfDead"]
        scores["teamSafe"] = scores["village"] - scores["selfAlive"]
        scores["confirmed"] = (scores["cargo"] * 75 + scores["hostage"] * 25) / len(
            matches
        )
        return scores

    results = []
    deltas = []
    tally = Counter()
    for plan, case, l, grid in product(PLANS, old.L.f.APPROACH, (1, 2), old.L.f.MODES):
        groups = [old.paths(days, plan, case, l, grid, s) for s in old.L.f.SIDES]
        require(groups[0].keys() == groups[1].keys(), "different openings")
        for where in ("all", *old.L.f.earlier.I.BLOCKS):
            items = [
                {
                    seed: fs
                    for seed, fs in g.items()
                    if where == "all"
                    or days[next(iter(fs.values()))]["source"] == where
                }
                for g in groups
            ]
            n = len(items[0])
            require(
                n == (64 if where == "all" else 32)
                and items[0].keys() == items[1].keys(),
                "unpaired cohort",
            )
            label = {
                "plan": plan,
                "case": case,
                "level": l,
                "grid": grid,
                "source": where,
                "n": n,
            }
            scores = {
                "previous": [old.count(s, days, {}, {}, "previous") for s in items]
            }
            for mode in CURRENT:
                pair = scores[mode] = [total(s, mode) for s in items]
                ref = (
                    "previous"
                    if mode == "quiet"
                    else "quiet"
                    if mode == "loose"
                    else "loose"
                )
                prev = scores[ref]
                if where == "all":
                    a, b = pair
                    results.append(
                        label
                        | {
                            "mode": mode,
                            "gap": a["confirmed"] - b["confirmed"],
                            "deathGap": a["dead"] - b["dead"],
                            "safeGap": a["village"] - b["village"],
                        }
                        | {
                            side + "_" + k: t[k]
                            for side, t in zip(old.L.f.SIDES, pair, strict=True)
                            for k in (*COUNTS, "teamDead", "teamSafe", "confirmed")
                        }
                    )
                left, right = [
                    a["confirmed"] - b["confirmed"]
                    for a, b in zip(pair, prev, strict=True)
                ]
                state = classify((left, left), (right, right))
                if where != "all":
                    tally[state] += 1
                delta = {
                    side + "_" + k: a[k] - b[k]
                    for side, a, b in zip(old.L.f.SIDES, pair, prev, strict=True)
                    for k in ("cargo", "hostage", "dead", "village", "uncertain")
                }
                deltas.append(
                    label
                    | {
                        "mode": mode,
                        "against": ref,
                        "own": left,
                        "ref": right,
                        "net": left - right,
                        "direction": state,
                    }
                    | delta
                )
    archive = prior.read_table(prior.PUBLIC / "history.csv") + [
        dict(
            scope="custody-full-d4",
            n=sum(tally.values()),
            **{k: tally[k] for k in LABELS},
        )
    ]
    return {"summary": results, "changes": deltas, "history": archive}


def samples(rows):
    groups = defaultdict(Counter)
    seeds = defaultdict(set)
    for r in rows:
        a = (r["arm"], r["mode"])
        t = groups[a]
        seeds[a].add(int(r["seed"]))
        t["n"] += 1
        for k in (*COUNTS, "turns", "moved", "firstN", "firstLive"):
            t[k] += int(r[k])
    return [
        dict(arm=k[0], mode=k[1], seeds=len(seeds[k]), **dict(t))
        for k, t in sorted(groups.items())
    ]
