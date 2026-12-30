"""Match the 4D approaches. A change of door duty does not change the clock."""

import gzip
import json
from collections import Counter, defaultdict
from unittest.mock import patch

from . import grid_policy as grid
from . import relief_pair as paired
from . import relief_workshop as run
from . import shelter_report as base
from .chain_catalog import require
from .outpost_score import bounds
from .validation import digest


def entry(q):
    plan = q.get("arrangement", "together")
    return {
        "wizard": 2 + int(plan == "rear"),
        "cleric": 2 - int(plan in ("partner", "duo")),
        "warlock": 2 - int(plan == "duo"),
    }


def doors(b):
    q = b["q"]
    require(
        q["hold"] == 2
        and q["gate"] == "two"
        and q["memory"] == "51b"
        and q["clock"] == "first"
        and not b["reports"]
        and not b["contact"],
        "different briefing",
    )
    timing = entry(q)
    expected = sorted(timing, key=lambda k: (timing[k], q["initiative"].index(k)))
    lead = expected[0]
    actual = [e for e in b["effects"] if e["type"] == "threshold"]
    actions = [e for e in b["orders"] if e[3] == "cross-door"]
    require([r["id"] for r in actual] == expected and len(actions) == 3, "reordered entry")
    for actor, e, o in zip(expected, actual, actions, strict=True):
        t = timing[actor]
        require(
            e["opened"] == (actor == lead)
            and e["at"] == t * 6
            and o == [t, actor, e["action"], "cross-door", None, 0],
            "unpaid door",
        )
        grid.consistent(
            e["prior"] == b["prefix"]["member"][actor]["speed"] and e["used"] == 10, "entry price"
        )
        actions_paid = [[a[0], a[3]] for a in b["orders"] if a[1] == actor and a[0] < t]
        require(actions_paid == [[k, "life-dodge"] for k in range(t)], "acted through door")
    for e in b["effects"]:
        if e["type"] == "enemy-turn" and e["round"] < timing[lead]:
            require(e.get("choice", {}).get("move", "wait") == "wait", "attacked before contact")
        if e["type"] == "enemy-turn" and e.get("attacks"):
            for h in e["attacks"]:
                if h[0] in timing:
                    require(e["round"] >= timing[h[0]], "attacked outside")
    require(b["watch"]["start"] == b["epoch"] and b["withdrawal"]["deadline"] == 30, "clock moved")


def change_guard(b, parent, antecedent):
    # Confirm the former line of sight, casualties and every prior charge.
    require(
        b["before"] == parent["before"]
        and b["preparation"] == parent["preparation"]
        and not b["rankEligible"],
        "wrong crew",
    )
    r = b["prefix"].get("response", {})
    past = parent["prefix"].get("response", {})
    opening = lambda z: {k: v for k, v in z.items() if k not in ("loss", "untilCheck")}
    require(opening(r) == opening(past), "unmatched rescue")
    base.audit.origin(antecedent, b)
    if "goal" in b:
        first = min(entry(b["q"]).values())
        # The old clock checker takes the first threshold as its hold
        # parameter. It must not change the actual time of the scout's attack.
        base.parent.audit.clock({**b, "q": {**b["q"], "hold": first}})
        base.money(b)
        doors(b)
    elif "loss" in r:
        loss = r["loss"]
        entered = [o for o in loss["orders"] if o[3] == "cross-door"]
        require(
            entered and all(entry(b["q"])[o[1]] == o[0] for o in entered), "teleported over the threshold"
        )
        require(any(o[0] == 0 and o[3] == "dagger-body" for o in loss["orders"]), "clock started late")


def geometry(mode, key, b):
    grid.consistent(b["q"]["grid"] == mode, "different ruler")
    if "arrangement" in b["q"]:
        # Only the historical single-round test is replaced. Keep the
        # original movement, pursuit, aperture and spell range checks.
        with patch.object(base.parent.audit.prev, "threshold", doors):
            base.audit.aperture(b)
    else:
        base.audit.aperture(b)


def first_attack(b):
    resp = b["prefix"].get("response", {})
    passage = resp.get("loss", {}).get("passage", b.get("effects", []))
    for e in passage:
        if e["type"] not in ("enemy-turn", "pursuit") or not e.get("attacks"):
            continue
        hits = e["attacks"]
        if isinstance(hits[0], dict):
            hits = [[a["id"], (a.get("damage") or {}).get("amount", 0)] for a in hits]
        return e["round"], hits[0][0], sum(h[-1] for h in hits if h[0] == hits[0][0])
    return -1, "", 0


def report(folder, tables, *, sample):
    from .relief_repeat import draws

    require(sample in ("prior", "repeat"), "unregistered workshop")
    summary = json.loads((base.PUBLIC / "summary.json").read_bytes())
    require(summary["programs"] == base.programs() and summary["sources"] == base.pins(), "stale workshop")
    dependency = json.loads((base.parent.PUBLIC / "summary.json").read_bytes())
    checks = {m: {} for m in grid.MODES}
    plans = (*run.PLANS, "duo")
    trial = {}
    processed = Counter()
    totals = defaultdict(Counter)
    same = defaultdict(dict)
    for who in run.outer.SUBJECTS:
        if sample == "repeat":

            def subset(step, who=who):
                rows = json.loads(gzip.decompress((folder / f"{who}-{step}.json.gz").read_bytes()))
                require([b["q"] for b in rows] == list(draws(who, step)), "changed confirmation seeds")
                trial[f"{who}/{step}"] = digest(rows)
                return rows

            originals = subset("originals")
            basecases, avoid = originals[::2], originals[1::2]
            fresh = subset("split")
            earlier = {("two", "pair", "clash", b["q"]["grid"], b["q"]["seed"]): b for b in subset("alert")}
        else:
            archives = run.historical(who)
            basecases = archives[who, "two", "pair", "clash"]
            avoid = archives[who, "two", "pair", "evade"]
            earlier = base.sealed(who, dependency)
            fresh = json.loads(gzip.decompress((folder / (who + ".json.gz")).read_bytes()))
        duo = json.loads(gzip.decompress((folder.parent / "duo" / (who + ".json.gz")).read_bytes()))
        require([r["q"] for r in duo] == paired.inputs(who), "unmatched advance")
        duo = duo[:128] if sample == "prior" else duo[128:]
        trial[who + "/duo"] = digest(duo)
        require(len(fresh) == 256, "paired entry sample")
        if sample == "prior":
            trial[who] = digest(fresh)
        for j, (parent, evade) in enumerate(zip(basecases, avoid, strict=True)):
            q = parent["q"]
            m, s = q["grid"], q["seed"]
            antecedent = earlier["two", "pair", "clash", m, s]
            for plan, b in zip(plans, (parent, evade, *fresh[j * 2 : j * 2 + 2], duo[j]), strict=True):
                expect = (
                    {**q, "arrangement": plan} if plan in plans[2:] else {**q, "openCover": plan == "evade"}
                )
                require(b["q"] == expect and (who, s, plan) not in checks[m], "different intervention")
                change_guard(b, parent, antecedent)
                checks[m][who, s, plan] = b
                k = (m, who, plan)
                d = totals[k]
                mask = base.score.direct(b)[0]
                lo, hi = bounds(mask)
                p = b["prefix"]
                c = p.get("response", {})
                loss = c.get("loss")
                t, target, harm = first_attack(b)
                d.update(
                    n=1,
                    wall=int(bool(c.get("start"))),
                    held=int("goal" in b),
                    lost=int(bool(loss)),
                    mageFirst=int(target == "wizard"),
                    secondFirst=int(target == "cleric"),
                    casterHit=harm * int(target == "wizard"),
                    partnerHit=harm * int(target == "cleric"),
                    disabled=int(mask[0] == "Y"),
                    withdraw=int(mask[1] == "Y"),
                    denied=int(mask[2] == "Y"),
                    low=lo,
                    high=hi,
                )
                processed[m, who, plan, s] += 1
                row = {
                    "sample": sample,
                    "who": who,
                    "seed": s,
                    "mode": m,
                    "plan": plan,
                    "outcome": p["reason"],
                    "mask": mask,
                    "attackRound": t,
                    "target": target,
                    "damage": harm,
                    "lostAt": loss["at"] - c["start"] if loss else "",
                    "remaining": c.get("left", ""),
                    "steps": len(loss["orders"]) if loss else len(b.get("orders", [])),
                }
                tables["shopTurns"].append(row)
                same[m, who, s][plan] = row
    require(len(totals) == 20 and set(processed.values()) == {1}, "missing store")
    for (m, who, plan), d in sorted(totals.items()):
        group = [v for (unit, x, s), v in same.items() if (unit, x) == (m, who)]
        require(d["n"] == 64 and all(set(v) == set(plans) for v in group), "missing door")
        both = [
            (v["together"], v[plan])
            for v in group
            if all(v[p]["outcome"] == "entered" for p in ("together", plan))
        ]
        ref = totals[m, "Ref", plan]
        tables["shop"].append(
            {
                "sample": sample,
                "mode": m,
                "who": who,
                "plan": plan,
                **d,
                "common": len(both),
                "oldStop": sum(a["mask"][0] == "Y" for a, z in both),
                "newStop": sum(b["mask"][0] == "Y" for a, b in both),
                "oldExit": sum(a["mask"][1] == "Y" for a, z in both),
                "newExit": sum(b["mask"][1] == "Y" for a, b in both),
                "floor": d["low"] / 128,
                "ceiling": d["high"] / 128,
                "netFloor": (d["low"] - ref["high"]) / 128 if who != "Ref" else 0,
                "netCeiling": (d["high"] - ref["low"]) / 128 if who != "Ref" else 0,
            }
        )
    return {"inputs": trial, "grid": grid.choose(checks, geometry)}
