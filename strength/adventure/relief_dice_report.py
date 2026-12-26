"""The same unexposed openings and one keyed supplement per real opportunity."""

import json
from collections import Counter, defaultdict

from . import relief_cave_report as cave
from . import relief_dice as replay
from .chain_catalog import require
from .secure_checks import direction
from .validation import digest


def report(parent, work, tables):
    folders, base = cave.read_rows(parent)
    spec = json.loads((work / "cases.json").read_bytes())
    inputs = spec["records"]
    require(
        inputs == cave.job.sim.inputs() and (work / "run.mjs").read_text() == replay.script(), "wrong party"
    )
    for who in folders:
        require(set(spec["paths"][who]) == set(replay.PLANS), "missing comparison")
        for tag in spec["paths"][who].values():
            cave.job.sim.field_edition.verify(work / tag)
    requests = json.loads((work / "costs.json").read_bytes())
    require(requests == [[c["i"], c["foe"], c["first"]] for c in base if c["first"]], "wrong decision")
    files = sorted(
        (json.loads(x) for f in work.glob("dice-*.jsonl") for x in f.read_text().splitlines()),
        key=lambda r: (r["i"], r["foe"]),
    )
    paired = {(r["i"], r["foe"]): r["outcomes"] for r in files}
    require(len(paired) == len(files) == len(requests), "missing die")
    allrows = defaultdict(Counter)
    for b in base:
        i, foe = b["i"], b["foe"]
        c = inputs[i]
        first = b["first"]
        role = c["key"]
        prior = b["outcomes"]["prior"]
        rows = paired.pop((i, foe)) if first else dict.fromkeys(replay.PLANS, prior)
        require(set(rows) == set(replay.PLANS), "branch mismatch")
        for plan, x in rows.items():
            state = x["states"]
            require(
                x["opened"] == prior["opened"]
                and len(state) == 4
                and set(state) <= set("AD")
                and x["received"] in (64800, None)
                and (x["delivered"] is None or x["received"] == 64800 < x["delivered"])
                and x["firstMove"] == int(first is not None and plan != "prior")
                and (plan != "once" or x["accepted"] == x["firstMove"])
                and x["reached"] <= x["carried"] <= x["accepted"] <= x["opportunities"],
                "invalid keyed treatment",
            )
            d = allrows[role, plan, foe, c["panel"]]
            d.update(
                n=1,
                gift=int(x["received"] is not None),
                delivered=int(x["delivered"] is not None),
                team=state.count("A"),
                together=int(state == "AAAA"),
                totalLoss=int(state == "DDDD"),
                self=int(state[0] == "A"),
                others=state[1:].count("A"),
                holds=x["holds"],
                accepted=x["accepted"],
                reached=x["reached"],
                involved=int(bool(first)),
                helper=int(bool(first) and state[first["helper"]] == "A"),
                patient=int(bool(first) and state[first["index"]] == "A"),
                both=int(bool(first) and state[first["helper"]] == state[first["index"]] == "A"),
            )
            if first:
                tables["diceTurns"].append(
                    {
                        "id": i,
                        "foe": foe,
                        "plan": plan,
                        "states": state,
                        "received": x["received"],
                        "delivered": x["delivered"],
                        "holds": x["holds"],
                        "slots": sum(x["charges"]),
                        "rounds": x["rounds"],
                    }
                )
    require(not paired and len(allrows) == 36, "unknown assignment")
    for (role, plan, foe, panel), d in sorted(allrows.items()):
        ref = allrows["reference", plan, foe, panel]
        require(
            d["n"] == (512 if panel == "primary" else 128) * (1 if role == "reference" else 2),
            "partial batch",
        )

        def net(key, persons=1, a=d, b=ref):
            return round((a[key] / a["n"] - b[key] / b["n"]) * 100 / persons, 6)

        tables["dice"].append(
            {
                "panel": panel,
                "role": role,
                "foe": foe,
                "plan": plan,
                **d,
                "giftNetPP": net("gift"),
                "selfNetPP": net("self"),
                "othersNetPP": net("others", 3),
                "teamNetPP": net("team", 4),
            }
        )
    normalized = {key: {k: v[k] * (1024 // v["n"]) for k in cave.METRICS} for key, v in allrows.items()}
    direction(
        tables,
        "relief-keyed",
        normalized,
        "reference",
        (("prior", "once"), ("prior", "step"), ("once", "step")),
        cave.METRICS,
        cave.PANELS,
    )
    return {
        "paths": spec["paths"],
        "steps": digest(files),
        "offers": len(requests),
        "arms": len(files) * len(replay.PLANS),
    }
