"""Separate B12 survival, observed contacts, previous assignments and mission delivery."""

from collections import defaultdict

from . import cavern_fall as fall
from . import cavern_sound as sound
from . import signal_tables as signals
from . import tabletop_cases as cases
from . import wing_report
from .field_profiles import require


def identity(m, j):
    return cases.identity(m, j)


def key(x):
    return tuple(x[k] for k in ("grid", "team", "seat", "plan", "seed"))


def describe(m, arm, j, r):
    f = r["route"]
    visit = r.get("visit")
    z = r.get("rescue")
    deep = f and f.get("deep")
    cry = deep and deep["call"]
    contact = f and f.get("contact")
    heard = sound.heard(cry, "home")
    witness = sound.heard(cry, "vault-assassin/0")
    vault = bool(
        cry
        and any(k.startswith("vault-") and d <= cry["range"] for k, d in cry["guards"])
    )
    earlier = contact and contact["news"]["orders"]
    primary = j[3] == "fixed"
    end = f["outcome"] if f else r["first"]["stop"]
    threatened = bool(f and f["join"])
    down = bool(threatened and end == "down")
    stats = wing_report.count("transfer", r)[1] if visit else {}
    people = z["people"] if z else []
    fee = next(
        (
            a["slots"]
            for a in r["released"]
            if a["id"] == j[-1]["world"]["situation"]["signal"]["responder"]
        ),
        [],
    )
    charge = (
        len(z["costs"]) if z else sum(fee) - sum(contact["slots"]) if contact else 0
    )
    require(charge >= 0, "restored slot")
    jump = bool(contact and any(t["op"] == "jump" for t in contact["aid"]["bark"]))
    info = signals.bearing(r)
    other = bool(
        visit and "first" in visit and not visit["after"]["briefing"]["facts"]["canPay"]
    )
    death = fall.review(m, r) if down else None
    return {
        "grid": m,
        "team": j[3],
        "seat": j[0],
        "plan": j[1],
        "seed": r["seed"],
        "batch": "prior" if r["seed"] < 350000000 else "check",
        "arm": arm,
        "entered": int(threatened),
        "retreat": int(bool(deep and any(item["rise"] for item in deep["records"]))),
        "refresh": sum(bool(x["renew"]) for x in deep["records"]) if deep else 0,
        "empty": int(bool(threatened and f["wild"] == 0)),
        "called": int(bool(cry)),
        "at": cry["at"] if cry else "",
        "where": cry["i"] if cry else "",
        "sound": cry["range"] if cry else "",
        "feet": cry["home"] if cry else "",
        "heard": int(heard),
        "vault": int(vault),
        "witness": int(witness),
        "vaultOnly": int(vault and not heard),
        "early": int(bool(earlier)),
        "earlyDoor": int(jump),
        "slots": charge,
        "down": int(down),
        "deadAtDepth": int(down and death["condition"] == "dead"),
        "stable": int(down and death["condition"] == "stable"),
        "awake": int(down and death["condition"] == "awake"),
        "alert": int(bool(z)),
        "lostAtPost": sum(1 - signals.home(a) for a in people),
        "postDeaths": sum(int(a["dead"]) for a in people),
        "inCove": int(
            bool(
                threatened and r["final"][0]["where"] == "cove" and r["final"][0]["hp"]
            )
        ),
        "reported": int(info),
        "unfunded": int(other) if primary else "",
        "installed": stats.get("installed", 0) if primary else "",
        "outcome": visit["after"]["stage"] if stats.get("contact") else end,
    }


SUM = [
    "entered",
    "retreat",
    "refresh",
    "empty",
    "called",
    "heard",
    "vault",
    "witness",
    "vaultOnly",
    "early",
    "earlyDoor",
    "slots",
    "down",
    "deadAtDepth",
    "stable",
    "awake",
    "alert",
    "lostAtPost",
    "postDeaths",
    "inCove",
    "reported",
    "unfunded",
    "installed",
]


def counts(rows):
    bags = defaultdict(list)
    fields = ["grid", "batch", "team", "seat", "plan", "arm"]
    for row in rows:
        bags[tuple(row[k] for k in fields)].append(row)
    results = []
    for k, v in sorted(bags.items()):
        require(len(v) == len({row["seed"] for row in v}) == 64, "unpaired roster")
        out = dict(zip(fields, k, strict=True), n=len(v))
        for name in SUM:
            a = [r[name] for r in v if r[name] != ""]
            require(len(a) in (0, len(v)), "partial result")
            out[name] = sum(a) if a else ""
        require(
            out["down"] == out["deadAtDepth"] + out["stable"] + out["awake"],
            "unclassified fall",
        )
        results.append(out)
    return results


# Only the committed six-cell slice is a full cross. Do not add differences
# observed under other policies to create an unmeasured environment.
INFO = {
    "A": ("private", "private-first"),
    "B": ("ordinary", "first"),
    "C": ("open", "open-first"),
}
METRICS = [
    "down",
    "alert",
    "earlyDoor",
    "slots",
    "lostAtPost",
    "postDeaths",
    "reported",
    "installed",
]


def interactions(rows):
    groups = defaultdict(dict)
    for x in rows:
        if x["team"] == "fixed" and x["seat"] == "Druid" and x["plan"] == "survey":
            groups[x["grid"], x["batch"], x["seed"]][x["arm"]] = x
    by = defaultdict(list)
    details = []
    for (m, b, seed), bag in sorted(groups.items()):
        for name in METRICS:
            for a, c in [("A", "B"), ("B", "C"), ("A", "C")]:
                first, second = [
                    tuple(bag[arm][name] for arm in INFO[k]) for k in (a, c)
                ]
                delta = (second[1] - second[0]) - (first[1] - first[0])
                by[m, b, a, c, name].append(delta)
                if delta:
                    details.append(
                        {
                            "grid": m,
                            "batch": b,
                            "seed": seed,
                            "from": a,
                            "to": c,
                            "metric": name,
                            "beforeJudged": first[0],
                            "beforeFirst": first[1],
                            "afterJudged": second[0],
                            "afterFirst": second[1],
                            "interaction": delta,
                        }
                    )
    out = []
    for (m, b, a, c, name), diffs in sorted(by.items()):
        require(len(diffs) == 64, "missing cell")
        out.append(
            {
                "grid": m,
                "batch": b,
                "from": a,
                "to": c,
                "metric": name,
                "n": len(diffs),
                "nonzero": sum(d != 0 for d in diffs),
                "positive": sum(d > 0 for d in diffs),
                "negative": sum(d < 0 for d in diffs),
                "sum": sum(diffs),
                "magnitude": sum(abs(d) for d in diffs),
            }
        )
    return out, details


def process(rows, controls):
    gathered = defaultdict(list)
    variation = []
    for x in rows:
        if x["arm"] == "original":
            continue
        k = key(x)
        before = controls[k]
        compare = {
            key_: x[key_]
            for key_ in ("grid", "team", "seat", "plan", "seed", "batch", "arm")
        }
        for metric in ("down", "alert", "reported", "installed", "slots"):
            compare[metric] = x[metric] - before[metric] if x[metric] != "" else ""
        variation.append(compare)
        if x["arm"] == "ordinary":
            gathered[x["grid"], x["batch"], x["team"], x["seat"], x["plan"]].append(
                compare
            )
    totals = []
    for k, items in sorted(gathered.items()):
        require(len(items) == 64, "partial pairing")
        for target in ("down", "alert", "reported", "installed", "slots"):
            effects = [r[target] for r in items if r[target] != ""]
            if effects:
                totals.append(
                    dict(
                        zip(("grid", "batch", "team", "seat", "plan"), k, strict=True),
                        metric=target,
                        more=sum(t > 0 for t in effects),
                        less=sum(t < 0 for t in effects),
                        change=sum(effects),
                    )
                )
    return variation, totals
