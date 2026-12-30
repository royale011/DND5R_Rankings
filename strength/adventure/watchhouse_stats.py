"""Conditional results. No aggregation of mutually exclusive actions into a class score."""

from collections import Counter, defaultdict

from . import watchhouse_audit as audit
from . import watchhouse_escort as escort
from . import watchhouse_street as street
from .chain_catalog import require


def identity(key):
    seed, n, mode, plan = key
    return {"seed": seed, "repeat": n, "mode": mode, "plan": plan}


def record(key, k, v, x):
    r = escort.carry(x, key[2] == "alternating")
    old = audit.initial(v)
    first = audit.initial(x)
    if k == "relief" and old:
        require(
            first and first[:6] == old[:6] and first[7] == old[7],
            "changed original hold",
        )
    shakes = [e for e in x["steps"] if e[1] == "grab" and e[2] == "corner"]
    target = bool(x["reached"])
    total = x["end"] - x["start"]
    return identity(key) | {
        "policy": k,
        "prior": int(v["reached"]),
        "original": int(bool(old)),
        "ledge": int(bool(old and old[7][2])),
        "caught": int(bool(first)),
        "north": int(bool(shakes)),
        "blocked": int(any(not e[5] for e in shakes)),
        "attempts": x["attempts"],
        "seconds": total,
        "hits": sum(e[1] == "strike" and e[8] > 0 for e in x["steps"]),
        "hp": x["hp"],
        "slots": x["heals"],
        "status": x["stop"],
        "delivery": int(target),
        "custodian": "recipient" if target else r["keeper"] if r else None,
        "street": r["street"] - x["end"] if r else None,
        "intake": r["intake"] - x["end"] if r else None,
    }


def departure(key, name, r):
    breaks = [e for e in r["actions"] if e[1] == "break"]
    lost = next((e for e in breaks if e[-1]), None)
    return identity(key) | {
        "policy": name,
        "sight": r["policy"],
        "exit": r["stop"],
        "checks": len(breaks),
        "earned": int(bool(lost)),
        "fleeting": int(
            bool(lost and not any(lost[3] < c < lost[4] for c in street.CORNERS))
        ),
        "roof": int(bool(lost and lost[4] <= street.RIM)),
        "level": r["wear"][0],
        "guard": r["wear"][1],
        "elapsed": r["at"] - r["release"],
        "cell": r["runner"],
        "confirmed": int(r["stop"] == "clear"),
    }


def summarize(incidents, departures):
    seats = defaultdict(dict)
    street_by = defaultdict(dict)
    for row in incidents:
        key = (row["mode"], row["plan"], row["seed"], row["repeat"])
        seats[key][row["policy"]] = row
    for row in departures:
        key = (row["mode"], row["plan"], row["seed"], row["repeat"])
        street_by[key][row["policy"], row["sight"]] = row
    groups = defaultdict(Counter)
    for (mode, plan, seed, n), cases in seats.items():
        for name, r in cases.items():
            baseline = (
                cases[name.removesuffix("-cure")]
                if name.endswith("-cure")
                else cases["relief"]
            )
            t = groups[mode, plan, name, seed]
            t["entries"] += 1
            for field in (
                "prior",
                "original",
                "ledge",
                "caught",
                "north",
                "blocked",
                "delivery",
                "slots",
                "hits",
            ):
                t[field] += r[field]
            t["healed"] += int(r["slots"] > 0)
            t["gained"] += int(r["delivery"] and not baseline["delivery"])
            t["lost"] += int(not r["delivery"] and baseline["delivery"])
            t["back"] += int(r["delivery"] and not r["prior"])
            t["newLoss"] += int(not r["delivery"] and r["prior"])
            t["afterHold"] += int(r["delivery"] and r["original"])
            t["afterLedge"] += int(r["delivery"] and r["ledge"])
            t["down"] += int(r["status"] == "knocked-out")
            t["yielded"] += int(r["status"] == "yielded")
            t["separate"] += int(r["custodian"] in ("post", "corner"))
            t["desk"] += int(r["custodian"] == "tail")
            if name not in ("relief", "cure"):
                continue
            entry = street_by[mode, plan, seed, n]
            ref = name if name == "relief" or r["slots"] else "relief"
            for policy in street.MODES if name == "relief" else ("lane",):
                s = entry.get((ref, policy))
                require(bool(s) == bool(r["delivery"]), "incomplete exit group")
                t[policy] += s["confirmed"] if s else 0
                if policy == "lane":
                    t["ongoing"] += int(
                        bool(s and s["exit"] in ("contested", "rope-contact"))
                    )
                    t["street"] += int(bool(s and s["exit"] == "street-contact"))
                    t["tired"] += int(bool(s and s["exit"] == "runner-stopped"))
    require(all(0 < c["entries"] <= 128 for c in groups.values()), "opening counts")
    fields = list(dict.fromkeys(name for t in groups.values() for name in t))
    return [
        dict(
            mode=m,
            plan=p,
            policy=k,
            seed=a,
            trials=128,
            **{f: c.get(f) for f in fields},
        )
        for (m, p, k, a), c in sorted(groups.items())
    ]
