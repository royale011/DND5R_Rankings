"""Price an immediate carrier swap against the same replacement, including unchanged runs."""

import json
from collections import Counter, defaultdict

from . import relief_fungi as job
from . import secure_checks
from . import secure_history as history
from .chain_catalog import require
from .validation import digest

FOES = ("wait", "fuel")
PANELS = ("primary", "repeat")
ROLES = ("reference", "regular", "translation")
METRICS = ("gift", "delivered", "self", "others", "team", "together", "totalLoss")
PAIRS = (("prior", "line"), ("prior", "step"), ("prior", "guard"), ("line", "step"), ("guard", "step"))


def read_rows(work):
    cases = json.loads((work / "cases.json").read_bytes())
    require(
        cases["records"] == job.sim.inputs() and set(cases["paths"]) == set(ROLES),
        "different cave participants",
    )
    for roles in cases["paths"].values():
        require(set(roles) == set(job.PLANS), "unpriced cave")
        for v in roles.values():
            job.sim.field_edition.verify(work / v)
    lines = sorted(
        (json.loads(x) for f in work.glob("worker-*.jsonl") for x in f.read_text().splitlines()),
        key=lambda r: (r["i"], r["foe"]),
    )
    require(len(lines) == 6400 and all("error" not in x for x in lines), "unfinished cave")
    return cases["paths"], lines


def verify(record, c, old):
    plan = record["first"]
    rows = record["outcomes"]
    require(set(rows) == (set(job.PLANS) if plan else {"prior"}), "missing policy")
    require(all(v == old[k] for k, v in rows["prior"].items() if k in old), "cave baseline drift")
    if plan:
        require(
            0 <= plan["helper"] < 4
            and 0 <= plan["index"] < 4
            and plan["helper"] != plan["index"]
            and 0 < plan["cost"] <= plan["available"] + 1e-6
            and plan["rate"] <= 0.5
            and plan["free"] > 0
            and plan["clear"] == all(a[0] <= -20 + 1e-7 for a in plan["pair"])
            and len(plan["prefix"]) == 64
            and plan["at"] >= rows["prior"]["opened"],
            "unpriced pair",
        )
    for tag in job.PLANS:
        x = rows[tag] if plan else rows["prior"]
        require(
            len(x["states"]) == 4
            and set(x["states"]) <= set("AD")
            and x["received"] in (64800, None)
            and (x["delivered"] is None or x["received"] == 64800 < x["delivered"])
            and x["reached"] <= x["carried"] <= x["accepted"] <= x["opportunities"]
            and x["carried"] <= x["holds"]
            and x["opened"] == rows["prior"]["opened"]
            and bool(x["firstMove"])
            == bool(
                plan
                and tag != "prior"
                and (tag == "step" or plan["clear"] or tag == "guard" and plan["hp"] > 6)
            ),
            "unaudited withdrawal",
        )
        if not x["accepted"]:
            require(x == rows["prior"], "anticipation")
        yield tag, x


def report(work, tables):
    paths, raw = read_rows(work)
    previous = job.prior.load(history.CAVE / "events.json.gz")
    require(
        len(previous["results"]) == 3200
        and previous["paths"] == job.prior.PATHS
        and previous["parents"] == job.prior.antecedents()
        and previous["rules"] == job.sim.evidence(),
        "upstream changed",
    )
    groups = defaultdict(Counter)
    opportunities = defaultdict(Counter)
    assigned = {}
    pairs = defaultdict(Counter)
    keyset = set()
    for j, (c, old) in enumerate(zip(job.sim.inputs(), previous["results"], strict=True)):
        expected = job.prior.expand(old, c)
        panel, role = c["panel"], c["key"]
        require(old["index"] == j and role in ROLES and panel in PANELS, "unregistered opening")
        for k, foe in enumerate(sorted(FOES)):
            case = raw[2 * j + k]
            require((case["i"], case["foe"]) == (j, foe), "mismatched cave")
            first = case["first"]
            fields = (panel, c["part"], c["seed"], c["policy"], c["geometry"], foe)
            before = case["outcomes"]["prior"]
            for plan, x in verify(case, c, expected[foe]):
                u = fields + (role, c["armor"], plan)
                require(u not in keyset, "duplicated run")
                keyset.add(u)
                state = x["states"]
                d = groups[panel, role, foe, plan]
                values = {
                    "gift": int(x["received"] is not None),
                    "delivered": int(x["delivered"] is not None),
                    "self": int(state[0] == "A"),
                    "others": state[1:].count("A"),
                    "team": state.count("A"),
                    "together": int(state == "AAAA"),
                    "totalLoss": int(state == "DDDD"),
                }
                assigned[u] = values
                d.update(values)
                d.update(
                    n=1,
                    changed=int(state != before["states"]),
                    rest=sum(x["charges"]),
                    rounds=x["rounds"],
                    plus=int(values["gift"] and before["received"] is None),
                    minus=int(not values["gift"] and before["received"] is not None),
                    **{
                        t: x[t]
                        for t in (
                            "opportunities",
                            "accepted",
                            "firstMove",
                            "carried",
                            "reached",
                            "holds",
                            "back",
                            "dash",
                            "detached",
                            "words",
                            "retreats",
                        )
                    },
                )
                if first:
                    for cue in ("all", "line" if first["clear"] else "partial"):
                        t = opportunities[panel, role, foe, cue, plan]
                        a, b = (int(state[first[z]] == "A") for z in ("helper", "index"))
                        t.update(
                            n=1,
                            helper=a,
                            patient=b,
                            both=a * b,
                            gift=values["gift"],
                            team=values["team"],
                            fromRear=int(first["previous"] == "rear"),
                            approach=int(first["approach"]),
                            firstMove=x["firstMove"],
                            accepted=x["accepted"],
                        )
                    tables["caveTurns"].append(
                        {
                            "id": j,
                            "panel": panel,
                            "role": role,
                            "foe": foe,
                            "plan": plan,
                            "seed": c["seed"],
                            "armor": int(c["armor"]),
                            "geometry": c["geometry"],
                            "policy": c["policy"],
                            "at": first["at"],
                            "helper": first["helper"],
                            "patient": first["index"],
                            "previous": first["previous"],
                            "available": first["available"],
                            "cost": round(first["cost"], 6),
                            "clear": int(first["clear"]),
                            "hpAtOffer": first["hp"],
                            "move": x["firstMove"],
                            "states": state,
                            "received": x["received"],
                            "delivered": x["delivered"],
                            "holds": x["holds"],
                            "steps": x["carried"],
                            "prefix": first["prefix"],
                        }
                    )
    for key, v in assigned.items():
        panel, *_, foe, role, _armor, plan = key
        a = assigned[key[:-3] + ("reference", False, plan)]
        if role != "reference":
            pairs[panel, role, foe, plan].update(a)
    reads = {}
    for (panel, role, foe, plan), d in sorted(groups.items()):
        n = (512 if panel == "primary" else 128) * (1 if role == "reference" else 2)
        require(
            d["n"] == n
            and (
                role == "reference"
                or all(
                    pairs[panel, role, foe, plan][k] == 2 * groups[panel, "reference", foe, plan][k]
                    for k in METRICS
                )
            ),
            "seat coverage",
        )
        row = {"panel": panel, "role": role, "foe": foe, "plan": plan, **d}
        for k in METRICS:
            denom = {"others": 3, "team": 4}.get(k, 1)
            ref = groups[panel, "reference", foe, plan]
            row[k + "NetPP"] = round((d[k] / n - ref[k] / ref["n"]) * 100 / denom, 6)
        row["supplyNet"] = round(row["giftNetPP"] * 0.325, 6)
        tables["cave"].append(row)
        # Keep primary and repeat separate. Counts within a panel are
        # normalized to a single opening, including the repeated armor pair.
        reads[role, plan, foe, panel] = [d, n]
    require(len(groups) == len(ROLES) * len(PANELS) * len(FOES) * len(job.PLANS), "missing cave condition")
    for (panel, role, foe, cue, plan), v in sorted(opportunities.items()):
        tables["caveContacts"].append(
            {"panel": panel, "role": role, "foe": foe, "cue": cue, "plan": plan, **v}
        )
    rates = {key: {k: v[k] * (1024 // n) for k in METRICS} for key, (v, n) in reads.items()}
    secure_checks.direction(tables, "relief-cave", rates, "reference", PAIRS, METRICS, PANELS)
    return {
        "inputs": paths,
        "trials": len(raw),
        "exposed": sum(bool(r["first"]) for r in raw),
        "readings": digest(raw),
    }
