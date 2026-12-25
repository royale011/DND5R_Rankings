"""Count a conditional replay once per environment. Explicitly separate incomplete outcomes."""

from collections import defaultdict

from . import friendly_results
from .chain_catalog import require
from .cloud_check import PC, selected
from .cloud_trial import CONTACT, POLICIES


def first_turn(dealt, still):
    # Already stable at 0, then hurt before the turn. No source of instant death.
    require(dealt in (1, 2) and type(still) is bool, "unsupported exposure")
    return sum(
        f < 20 and dealt + (2 if f == 1 else int(f < 10)) + int(still) >= 3
        for f in range(1, 21)
    )


def describe(v):
    q = v["q"]
    m = friendly_results.measure(v)
    opened = selected(v, "open")
    later = [e for e in selected(v, "sight") if e.get("centre")]
    memory = [x for x in later if x["memory"]]
    hazard = selected(v, "save")
    steps = selected(v, "step")
    pc = [e for e in v["final"] if e["id"] in PC]
    stop = v["stop"] or "done"
    missed = [x for x in memory if x["available"]]
    watch = [x for x in v["branch"] if x["stage"] == "call heard"]
    awake = [x for x in selected(v, "end") if x["at"] == CONTACT and x["hp"] > 0]
    entered = next((h for h in hazard if h["why"] == "cast"), None)
    first_hits = [
        x
        for x in v["blastsTaken"]
        if x["at"] == CONTACT and x["id"] == "cleric" and x.get("why") != "end"
    ]
    has_ward = bool(opened and opened[0]["prepared"][0][2][4])
    paid = any(e["reason"] == "dispel" for e in selected(v, "clear"))
    cutoff = [
        x
        for x in v["fog"]
        if x["kind"] == "fog-end" and x["at"] == CONTACT and x["id"] == "cleric"
    ]
    return {
        "lane": q["lane"],
        "retry": q["retry"],
        "origin": q["origin"],
        "answer": q["answer"],
        "feature": q["feature"],
        "batch": "first" if q["retry"] <= 16 else "more",
        "variant": "fresh" if q.get("fresh") else "fixed",
        "attack": "fire" if q.get("fireOnly") else "fog",
        "attempted": sum(e["name"] == "Cloudkill" for e in selected(v, "sight")),
        "cloud": len(opened),
        "previous": int(bool(memory)),
        "blocked": int(bool(missed)),
        "indirect": len(memory),
        "blindShots": len(missed),
        "reserve": int(has_ward),
        "dispel": int(paid),
        "targets": len(entered["checks"]) if entered else 0,
        "entryLoss": sum(
            h["before"]["hp"] - h["after"]["hp"]
            for h in v["blastsTaken"]
            if h.get("why") == "cast"
        ),
        "endSaves": sum(len(h["checks"]) for h in hazard if h["why"] == "end"),
        "moved": len({e["id"] for e in steps if e["dir"] > 0}),
        "feet": sum(e["feet"] for e in steps if e["dir"] > 0),
        "escaped": sum(int(e["clear"]) for e in steps if e["dir"] > 0),
        "combatants": len(awake),
        "guardHits": len(first_hits),
        "clericLostTurn": int(bool(cutoff and cutoff[0]["dead"])),
        "clericDead": int(any(x["dead"] and x["id"] == "cleric" for x in pc)),
        "breaks": m["breaks"],
        "counter": m["counter"],
        "fifth": m["fifth"],
        "pact": m["pact"],
        "laterCounters": sum(
            e["kind"] == "proxy-answer"
            and e["at"] > CONTACT
            and e["host"].startswith("west-")
            for e in v["contest"]
        ),
        "team": sum(int(x["hp"] > 0) for x in pc),
        "deaths": m["deaths"],
        "who": m["who"],
        "clear": int(not any(not h["dead"] for h in v["visitorsWest"])),
        "separated": int(stop == "separated"),
        "lost": m["lost"],
        "call": int(v["left"] == "requested"),
        "pending": m["request"],
        "continued": len(watch),
        "read": int(any(x["stage"] == "gate after call" for x in v["branch"])),
        "route": m["route"],
        "full": m["full"],
        "gates": m["gates"],
        "stop": stop,
        "at": m["at"],
    }


def diff(r, s):
    require(all(r[k] == s[k] for k in ("retry", "lane")), "mismatched contact")
    a, b = [set(x["who"].split()) for x in (r, s)]
    return {
        "gained": int(s["full"] > r["full"]),
        "lostFull": int(s["full"] < r["full"]),
        "avoided": len(a - b),
        "added": len(b - a),
        "moreClear": int(s["clear"] > r["clear"]),
        "lessClear": int(s["clear"] < r["clear"]),
    }


def collect(rows):
    omit = {
        "retry",
        "at",
        "stop",
        "who",
        "batch",
        "origin",
        "feature",
        "answer",
        "lane",
        "attack",
        "variant",
    }
    return {"n": len(rows)} | {
        k: sum(r[k] for r in rows) for k in rows[0] if k not in omit
    }


def combine(visits, extensions):
    primary = {}
    responses = {}
    switches = []
    for x in visits:
        a = (x["lane"], x["origin"], x["feature"], x["retry"])
        if x["answer"] == "move":
            primary[a] = x
        else:
            responses[a, x["answer"]] = x
    require(
        len(primary) == 320 and len(responses) == len(visits) - len(primary),
        "duplicate trial",
    )
    groups = defaultdict(list)
    pairs = []
    for k, v in primary.items():
        lane, point, feature, i = k
        ref = primary[lane, point, "plain", i]
        for choice in POLICIES if feature == "plain" else ("move",):
            reached = choice == "move" or bool(
                v["cloud"]
                and (
                    choice == "hold"
                    or choice == "wait"
                    and v["previous"]
                    or choice == "dispel"
                    and v["reserve"]
                )
            )
            if choice != "move":
                require(
                    ((k, choice) in responses) == reached,
                    "missing or extra intervention",
                )
            result = responses[k, choice] if choice != "move" and reached else v
            delta = diff(ref, result)
            pairs.append(
                dict(
                    lane=lane,
                    origin=point,
                    feature=feature,
                    answer=choice,
                    retry=i,
                    run=int(reached),
                    before=ref["stop"],
                    after=result["stop"],
                    **delta,
                )
            )
            row = result | delta | {"run": int(reached)}
            for part in ("all", v["batch"]):
                groups[lane, point, feature, choice, part].append(row)
            if v["cloud"] and feature == "plain":
                groups[lane, point, feature, choice, "formed"].append(row)
    summary = []
    for (lane, point, feature, answer, part), records in groups.items():
        n = {"all": 32, "formed": 14, "first": 7, "more": 25}[part]
        require(
            len(records) == n and len({x["retry"] for x in records}) == n,
            "different denominator",
        )
        summary.append(
            dict(
                lane=lane,
                origin=point,
                feature=feature,
                answer=answer,
                block=part,
                **collect(records),
            )
        )
    extra = defaultdict(dict)
    for r in extensions:
        extra[r["lane"], r["attack"], r["variant"]][r["retry"]] = r
    follow = []
    for (lane, attack, version), records in sorted(extra.items()):
        require(
            len(records) == 14 and set(records) == set(extra[lane, "fog", "fixed"]),
            "unmatched mortality draws",
        )
        old = extra[lane, attack, "fixed"]
        comparison = extra[lane, "fire", version]
        follow.append(
            dict(
                lane=lane,
                attack=attack,
                variant=version,
                **collect([x | diff(comparison[i], x) for i, x in records.items()]),
            )
        )
        for i, x in sorted(records.items()):
            switches.append(
                dict(
                    lane=lane,
                    attack=attack,
                    variant=version,
                    retry=i,
                    original=old[i]["stop"],
                    now=x["stop"],
                    originalDead=old[i]["who"],
                    nowDead=x["who"],
                    **diff(old[i], x),
                )
            )
    require(len(follow) == 8, "missing control")
    return {
        "summary": summary,
        "visits": visits,
        "pairs": pairs,
        "follow": follow,
        "stages": extensions,
        "switches": switches,
    }


def continued(after, substitutes):
    out = []
    groups = defaultdict(dict)
    for x in after + substitutes:
        if x["attack"] != "fog":
            continue
        group = groups[x["lane"], x["variant"], x["feature"]]
        require(x["retry"] not in group, "doubled result")
        group[x["retry"]] = x
    for (lane, variant, feature), group in sorted(groups.items()):
        ref = groups[lane, variant, "plain"]
        require(
            ref.keys() == group.keys() and len(group) == 14, "changed initial exposure"
        )
        for phase in ("all", "first", "more"):
            paired = [
                v | diff(ref[k], v)
                for k, v in group.items()
                if phase == "all" or v["batch"] == phase
            ]
            out.append(
                {
                    "lane": lane,
                    "variant": variant,
                    "feature": feature,
                    "batch": phase,
                    **collect(paired),
                }
            )
    require(len(out) == 48, "missing selected power")
    return out
