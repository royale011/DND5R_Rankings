"""Check the complete replays before writing any public aggregate."""

import json
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from . import expedition_diagnostic as exact
from . import expedition_limits as limits
from . import expedition_run as run
from . import expedition_supply as supply
from . import gatehouse as gate
from . import gatehouse_adapt as adapt
from . import gatehouse_trials as controls
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

CREW = ("wizard", "cleric", "warlock", "rogue")
MARKS = [57600, 171000, 430200]
STAGES = ["occupancy", "movement", "signal"]
PROGS = [
    "expedition_limits.py",
    "gatehouse_adapt.py",
    "expedition_patients.mjs",
    *(Path(m.__file__).name for m in (supply, run.edition, run, gate, controls, exact)),
    *run.edition.FILES,
    run.SCRIPT.name,
    controls.SCRIPT.name,
    "gatehouse.mjs",
    "expedition_sources.json",
    "expedition_review.py",
]
REPORT = run.REPORT


def read(p):
    return list(map(json.loads, p.read_bytes().splitlines()))


def check_budget(r, o, plan):
    a = r["supplies"]
    require(
        a["policy"] == o["policy"] and a["issuedCp"] == plan["initial"]["cash"],
        "changed grant",
    )
    require(
        tuple(v["id"] for v in a["loads"]) == CREW
        and all(
            x["other"] + max(x["book"], x["index"]) + 1 <= x["capacity"]
            for x in a["loads"]
        ),
        "unverified pack",
    )
    require(
        [sum(x[k] for x in a["loads"]) for k in ["book", "index"]] == plan["lb"],
        "double-counted contents",
    )
    used = a["used"]
    require(
        [v["day"] for v in used]
        == list(range(-3, 1 + len([p for p in r["rests"] if p["kind"] == "long"])))
        and all(
            v["at"] == v["day"] * 86400 and v["pints"] == 32 and v["issuedRations"] == 4
            for v in used
        ),
        "missing food or water",
    )
    expected = plan["cash"]
    cash = expected
    food = plan["stock"]["Rations"]
    purchases = [x for x in a["ledger"] if "purchase" in x]
    require(
        len(purchases) <= 1
        and bool(purchases)
        == (
            bool(o.get("revisit"))
            and r["stop"] not in ("return-unfunded", "shop-stock-unknown")
        ),
        "wrong purchase",
    )
    if purchases:
        x = purchases[0]
        require(
            x["cost"] == 1500
            and x["refill"] == 28
            and x["at"] - r["found"] >= 3 * 86400
            and [m["to"] for m in a["ledger"] if "leg" in m]
            == ["road1", "road2", "town", "road2", "road1", "forest"]
            and len(r["rests"]) == 7
            and r["approach"] > 7 * 86400,
            "missing return trip",
        )
        cash -= 1500
        food += 28
    require(
        a["cash"] == cash >= 0
        and food - 4 * len(used) == a["foodLeft"] >= 0
        and a["reserved"] == (a["foodLeft"] >= 12),
        "supply conservation",
    )
    if r["stop"] == "shop-stock-unknown":
        require(
            o.get("soldOut") and not r["checks"] and a["ledger"][-1]["to"] == "town",
            "remote access",
        )
    if r["stop"] == "return-unfunded":
        require(
            expected < 1500 and not r["checks"] and not a["ledger"], "unpaid expedition"
        )
    if "rig" in r:
        rig = r["rig"]
        require(
            len(rig["lines"]) == plan["stock"]["Rope"] + len(purchases)
            and rig["reach"] == len(rig["lines"]) * o["feet"] - 10,
            "unearned reach",
        )
        if rig["used"]:
            require(
                rig["reach"] >= 80
                and o["anchor"] != "none"
                and [q["knot"] for q in r["cache"]["knots"] if q["made"]]
                == ["join", "anchor"]
                and all((x["face"] + 5 >= 10) == x["made"] for x in r["cache"]["knots"])
                and all(
                    t["at"] == "lip" and not t["holder"]
                    for t in a["stock"]
                    if t["id"] in rig["lines"]
                ),
                "unsecured rope",
            )
            if o["anchor"] == "ledge":
                hooks = rig["hook"]
                require(
                    hooks[-1]["success"]
                    and sum(x["success"] for x in hooks) == 1
                    and all(
                        x["mod"] == 3 and x["success"] == (x["face"] + 3 >= 13)
                        for x in hooks
                    ),
                    "unearned catch",
                )
        elif r["checks"]:
            require(o.get("bare") is True, "free unsecured approach")
    require(
        all(q["hp"] > 0 for q in r["initial"])
        and r["found"] > r["offRoad"] > r["start"],
        "stranded crew",
    )
    require(all(x["at"] < r["found"] for x in a["collection"].values()), "future item")
    return cash


def check_magic(r, o):
    initial, final = r["initial"], r["final"]
    require(
        tuple(x["id"] for x in final) == CREW and not any(p["ready"] for p in initial),
        "wrong initial preparation",
    )
    start = initial
    last = 0
    for rest in r["rests"]:
        long = rest["kind"] == "long"
        require(
            rest["start"] >= r["found"]
            and rest["at"] - rest["start"] == (28800 if long else 3600)
            and len(set(rest["events"])) == 4
            and (not long or rest["start"] - last >= 57600),
            "illegal recovery",
        )
        if long:
            last = rest["at"]
        if rest["replace"]:
            require(
                long
                and rest["replace"] == "Silence"
                and not rest["before"][1]["ready"],
                "early counterspell",
            )
        start = rest["after"]
    require(
        final[1]["ready"] == (o.get("prepare") == "Silence"), "unauthorized preparation"
    )
    for x, y, z in zip(initial, start, final, strict=True):
        slots = y["slots"].copy()
        for c in r["casts"]:
            if c["id"] != x["id"]:
                continue
            if c["route"] == "slot":
                slots[c["rank"] - 1] -= 1
            elif c["route"] == "ritual":
                require(c["spell"] == "Silence" and c["rank"] == 2, "wrong ritual")
            else:
                require(
                    c["route"] == "cantrip" and c["spell"] == "Guidance", "unpaid cast"
                )
        require(
            x["arrows"] == y["arrows"] == z["arrows"]
            and z["slots"] == slots
            and all(k >= 0 for k in slots),
            "stale resources",
        )
    for e in r.get("treatments", []):
        require(
            o.get("treat")
            and 0 < e["before"] <= 12
            and e["after"] == min(24, e["before"] + e["points"])
            and any(
                c["id"] == "cleric"
                and c["spell"] == "Cure Wounds"
                and c["target"] == "cleric"
                and c["at"] == e["at"]
                and c["rank"] == e["rank"]
                for c in r["casts"]
            ),
            "unpaid recovery",
        )
    if "quiet" in r:
        q = r["quiet"]
        require(
            o["clearPath"]
            and q["until"] == q["from"] + 600
            and q["from"] - q["start"] == (606 if o["ritual"] else 6)
            and sum(c["spell"] == "Silence" for c in r["casts"]) == 1
            and all(c["spell"] != "Guidance" for c in r["casts"])
            and all(q["from"] < p["at"] < q["until"] for p in r["passages"]),
            "impossible ward",
        )
    else:
        require(not any(c["spell"] == "Silence" for c in r["casts"]), "free effect")


def check_scene(r, o):
    arrivals = []
    exits = []
    seen = set()
    last = 0
    for e in r["passages"]:
        key = e["id"], e["from"]
        require(
            e["id"] in CREW
            and key not in seen
            and e["at"] >= max(last, r["found"])
            and {e["from"], e["to"]} == {"lip", "kitchen7"},
            "invalid crossing",
        )
        seen.add(key)
        last = e["at"]
        if e["to"] == "kitchen7":
            if e["living"]:
                arrivals.append(e["id"])
        else:
            require(set(arrivals) == set(CREW), "premature withdrawal")
            exits.append(e["id"])
    full = len(arrivals) == 4
    safe = (
        full
        and len(exits) == 4
        and all(
            p["at"] == "forest" and p["hp"] > 0 and not p["dead"] for p in r["final"]
        )
    )
    require(
        r["entrance"] is (True if full else None)
        and r["withdrawal"] is (True if safe else None)
        and safe == (r["stop"] == "back-in-forest")
        and r["rankEligible"] is False,
        "fabricated outcome",
    )
    for q in r["checks"]:
        guide = q["spell"] == "Guidance"
        require(
            q["dc"] == (5 if r["rig"]["used"] else 15)
            and q["skill"] == -1
            and q["saveMod"] == -1
            and q["second"] is None
            and (1 <= q["bonus"] <= 4 if guide else q["bonus"] == 0),
            "changing a check",
        )
        if guide:
            casts = [
                c
                for c in r["casts"]
                if c["id"] == "cleric"
                and c["spell"] in ("Silence", "Guidance")
                and c["at"] < q["at"]
            ]
            require(
                casts
                and casts[-1]["target"] == q["id"]
                and casts[-1]["until"] > q["at"]
                and casts[-1]["spell"] == "Guidance",
                "expired or foreign buff",
            )
        margin = q["face"] + q["skill"] + q["bonus"] - q["dc"]
        sv = q["savingThrow"]
        require(
            (margin <= -5) == (sv is not None)
            and margin == q["margin"]
            and q["result"]
            == (
                "made"
                if margin >= 0
                else "fell" if sv is not None and sv + q["saveMod"] < 10 else "stalled"
            ),
            "wrong fall",
        )
    falls = r.get("falls", [])
    require(
        len(falls) == sum(c["result"] == "fell" for c in r["checks"])
        and sum(q["slow"] for q in falls)
        == sum(c["spell"] == "Feather Fall" for c in r["casts"]),
        "phantom reaction",
    )
    for f in falls:
        require(
            1 <= f["coals"] <= 6
            and f["hp"] == max(0, f["before"] - f["impact"] - f["coals"])
            and f["slow"] == (f["impact"] == 0),
            "prevented collateral damage",
        )
        if f.get("suppressed"):
            require(
                "quiet" in r and r["quiet"]["from"] < f["at"] < r["quiet"]["until"],
                "silent with no ward",
            )
    return arrivals


def check_contact(r, o):
    contact = r.get("alert")
    a = contact or r.get("isolated")
    guards = r["guards"]
    require(
        [p["at"] for p in guards["passed"]] == [t for t in MARKS[1:] if t <= r["at"]],
        "missing reinforcements",
    )
    if contact:
        require(
            contact["guard"] in contact["station"]
            and contact["atBottom"]
            and contact["contact"] <= r["at"]
            and r["withdrawal"] is None,
            "no valid guard",
        )
        if not contact["seen"]:
            require(
                sum(x["feet"] for x in contact["steps"]) == o["distance"]
                and guards["end"]["byStation"]["kitchen7"] == 1
                and guards["end"]["byStation"].get("cave5", 0)
                == len(contact["station"]) - 1,
                "cloned guard",
            )
        if contact["cue"] != "fall":
            require(
                contact["seen"] or r["sound"][-1]["range"] >= o["distance"],
                "unheard alert",
            )
    for e in r.get("sound", []):
        require(
            2 <= e["audible"] <= 12
            and e["range"] == e["audible"] * (5 if e["cue"] == "landing" else 10),
            "hearing range",
        )
    require(
        sum(x["trigger"] for x in r.get("sound", [])) == int(bool(contact)),
        "contact mismatch",
    )
    med = r["supplies"]["medical"]
    used = 0
    for e in a["aid"] if a else ():
        require(
            e["by"] in a["atBottom"]
            and e["by"] != r["fall"]["id"]
            and e["at"] > a["at"],
            "remote first aid",
        )
        if e["method"] == "Healer's Kit":
            require(
                any(
                    t["id"] == "first-aid" and t["holder"] == e["by"]
                    for t in r["supplies"]["stock"]
                )
                and e["before"]["hp"] == e["after"]["hp"],
                "kit custody or healing",
            )
            used += 1
        if e["method"] == "Healing Word":
            require(
                e["by"] == "cleric"
                and any(
                    c["spell"] == "Healing Word"
                    and c["at"] == e["at"]
                    and c["target"] == r["fall"]["id"]
                    for c in r["casts"]
                ),
                "free healing",
            )
    require(med["capacity"] - used == med["remaining"] >= 0, "charge mismatch")
    if "interception" in r:
        x = r["interception"]
        require(
            contact
            and contact["contact"] == x["at"]
            and all(v["total"] == v["face"] + v["dex"] for v in x["initiative"]),
            "untriggered encounter",
        )
        if "command" in x:
            q = x["command"]
            require(
                o["intervene"]
                and x["canTry"]
                and q["halt"] == (q["face"] + q["modifier"] < q["dc"])
                and q["halt"] == ("attempt" not in x)
                and any(
                    c["spell"] == "Command" and c["target"] == contact["guard"]
                    for c in r["casts"]
                ),
                "invalid Halt",
            )
        if "attempt" in x:
            v = x["attempt"]
            require(
                v["target"] in contact["atBottom"]
                and v["dc"] == 13
                and v["held"] == (v["mod"] + v["face"] < 13),
                "invalid contest",
            )
    return used


def compact(r, o, plan, front):
    require(
        r["start"] == front["at"]
        and r["prefix"] == front["prefix"]
        and [q["hp"] for q in r["initial"]] == front["hp"],
        "invalid gate transfer",
    )
    cash = check_budget(r, o, plan)
    check_magic(r, o)
    arrivals = check_scene(r, o)
    used = check_contact(r, o)
    alert = r.get("alert") or r.get("isolated", {})
    return {
        "choice": r["choice"],
        "seed": r["seed"],
        "plan": r["plan"],
        "at": r["at"],
        "stop": r["stop"],
        "entered": len(arrivals),
        "parts": limits.measures(r, MARKS),
        "withdrawn": r["withdrawal"] is True,
        "hp": [p["hp"] for p in r["final"]],
        "dead": [p["id"] for p in r["final"] if p["dead"]],
        "stable": [p["id"] for p in r["final"] if p["stable"]],
        "cash": cash,
        "uses": used,
        "knocked": any(not n["hp"] for n in r.get("falls", [])),
        "falls": len(r.get("falls", [])),
        "guards": len(alert.get("station", [])),
        "cue": r.get("alert", {}).get("cue"),
        "actions": [x["method"] for x in alert.get("aid", [])],
        "spells": dict(Counter(x["spell"] for x in r["casts"])),
        "witness": digest(r),
    }


def aggregate(rows):
    keys = defaultdict(list)
    for r in rows:
        keys[r["choice"], r["plan"]].append(r)
    totals = {k: {} for k in run.MODES}
    for (choice, plan), part in keys.items():
        totals[choice][plan] = {
            "n": len(part),
            "entry": sum(x["entered"] == 4 for x in part),
            "back": sum(x["withdrawn"] for x in part),
            "contact": sum(bool(x["cue"]) for x in part),
            "down": sum(x["knocked"] for x in part),
            "stable": sum(bool(x["stable"]) for x in part),
            "dead": sum(bool(x["dead"]) for x in part),
            "kitUses": sum(x["uses"] for x in part),
            "falls": sum(x["falls"] for x in part),
            "oneTurnStopped": sum(x["stop"] == "first-turn-halted" for x in part),
            "firstGrab": sum(x["stop"] == "first-grab-held" for x in part),
            "completedBy": [
                sum(x["withdrawn"] and x["at"] < t for x in part) for t in MARKS
            ],
        }
    return totals


def gate_stats(rows):
    result = {}
    for stage in ["prior", *STAGES]:
        index = {}
        for mode in run.MODES:
            sample = [r for r in rows if r["choice"] == mode and r["stage"] == stage]
            if not sample:
                continue
            index[mode] = {
                "n": len(sample),
                "complete": sum(x["clear"] for x in sample),
                "entered": sum(x["full"] for x in sample),
                "deaths": sum(bool(x["dead"]) for x in sample),
                "stillOpen": sum(
                    len(set(limits.halves(x["occupants"], x["dead"], x["clear"]))) > 1
                    for x in sample
                ),
                "signalled": sum(bool(x["signals"]) for x in sample),
                "guardInDoor": sum(x["delayed"] > 0 for x in sample),
                "gaps": sum(bool(x["gaps"]) for x in sample),
            }
        result[stage] = index
    by = {(x["stage"], x["choice"], x["seed"]): x for x in rows}
    for left, right in [("prior", "movement"), ("movement", "signal")]:
        key = left + "-" + right
        result[key] = {}
        for mode in run.MODES:
            paired = [
                (r, by[right, mode, n])
                for (stage, k, n), r in by.items()
                if k == mode and stage == left
            ]
            result[key][mode] = {
                "acquired": sum(not x["clear"] and y["clear"] for x, y in paired),
                "lost": sum(x["clear"] and not y["clear"] for x, y in paired),
                "newDeath": sum(not x["dead"] and bool(y["dead"]) for x, y in paired),
                "avoidedDeath": sum(
                    bool(x["dead"]) and not y["dead"] for x, y in paired
                ),
                "changed": sum(x["prefix"] != y["prefix"] for x, y in paired),
            }
    return result


def gate_row(x, previous=False):
    if previous:
        return {
            **{k: x[k] for k in ("seed", "choice", "dead", "at", "prefix")},
            "stage": "prior",
            "full": len(x["entry"]) == 4,
            "occupants": list(x["entry"]),
            "clear": x["stop"] == "all-four-withdrew",
            "stopped": x["stop"],
            "signals": [],
            "delayed": 0,
            "gaps": x["gaps"] if x["stop"] == "implementation-gap" else [],
        }
    return {
        k: x[k]
        for k in (
            "stage",
            "seed",
            "choice",
            "dead",
            "at",
            "full",
            "occupants",
            "clear",
            "signals",
            "delayed",
            "gaps",
            "stopped",
            "prefix",
        )
    }


def check_gates(rows):
    index = {(x["stage"], x["choice"], x["seed"]): x for x in rows}
    require(len(rows) == len(index) == 1536 * 3 + 55, "missing door comparison")
    for x in rows:
        if x["stage"] == "prior":
            continue
        require(not x["clear"] or x["full"] and not x["dead"], "false withdrawal")
        require(not x["signals"] or x["stage"] == "signal", "unavailable announcement")
        for t, a, b, added, dist in x["signals"]:
            require(
                t <= x["at"] and a != b and added and 0 <= dist <= 30,
                "unavailable report",
            )
        if x["stage"] == "signal" and not x["signals"]:
            require(
                x["prefix"] == index["movement", x["choice"], x["seed"]]["prefix"],
                "strategy changed without a signal",
            )
    for k in run.MODES:
        for n in [
            x["seed"] for x in rows if x["stage"] == "prior" and x["choice"] == k
        ]:
            require(
                all((stage, k, n) in index for stage in ("movement", "signal")),
                "changed opening set",
            )
    return gate_stats(rows)


def validate(work):
    run_data = json.loads((work / "run.json").read_bytes())
    front = read(work / "front.jsonl")
    old, eligible = run.eligible()
    run.check(front, old, eligible)
    require(
        run_data["base"] == run.edition.BASE
        and digest(front) == run_data["openings"]
        and run_data["rankEligible"] is False,
        "wrong gate version",
    )
    for address in set(run_data["editions"].values()):
        verify_bundle(work / address, address)
    conditions = run_data["policies"]
    require(
        set(conditions) == set(run_data["order"])
        and len(conditions) == len(run_data["order"]),
        "changed plan list",
    )
    journeys = [row for mode in run.MODES for row in read(work / (mode + ".jsonl"))]
    require(
        [(x["choice"], x["seed"], x["plan"]) for x in journeys]
        == [
            (m, n, k)
            for m in run.MODES
            for k in run_data["order"]
            for choice, n in sorted(eligible)
            if choice == m
        ]
        and digest(journeys) == run_data["journeys"],
        "missing trials",
    )
    opening = {(x["choice"], x["seed"]): x for x in front}
    trial = supply.study(supply.catalog())
    traces = []
    summary = []
    for x in journeys:
        mode, n, k = x["choice"], x["seed"], x["plan"]
        o = conditions[k]
        summary.append(compact(x, o, trial["plans"][o["policy"]], opening[mode, n]))
        if (
            (
                mode == "ordinary"
                and (
                    (
                        n == 2467228
                        and k
                        in ("firstAid", "noKit", "withKit", "holdKit", "triageFirst")
                    )
                    or (
                        n == 2255049
                        and k
                        in (
                            "silence",
                            "late",
                            "thwart",
                            "hook",
                            "outfitted",
                            "silentReturn",
                        )
                    )
                    or n == 2255051
                    and k == "advance"
                )
            )
            or (mode == "hurry" and n == 2255027 and k in ("noStage", "treat"))
            or (mode == "react" and n == 2255236 and k in ("late", "outfitted"))
        ):
            traces.append(x)
    controls_dir = work / "controls"
    gates = read(controls_dir / "gate.jsonl")
    proof = json.loads((controls_dir / "gate.json").read_bytes())
    require(
        digest(gates) == proof["results"] and proof["rankEligible"] is False,
        "replay mismatch",
    )
    for h in set(proof["editions"].values()):
        verify_bundle(controls_dir / h, h)
    combined = [gate_row(x, True) for x in front] + [gate_row(x) for x in gates]
    check_gates(combined)
    # Keep full endpoints for the 55 previously unresolved cases and for
    # every change in confirmed withdrawal or casualty outcome.
    examples = []
    pairs = {(x["stage"], x["choice"], x["seed"]): x for x in combined}
    for x in gates:
        s, m, n = x["stage"], x["choice"], x["seed"]
        old = pairs["movement" if s == "signal" else "prior", m, n]
        if (
            s == "occupancy"
            or (("occupancy", m, n) in pairs)
            or any(x[k] != old[k] for k in ("dead", "clear", "full"))
        ):
            examples.append(x)
    extra = work / "adaptive"
    alt = json.loads((extra / "adaptive.json").read_bytes())
    for h in set(alt["editions"].values()):
        verify_bundle(extra / h, h)
    patients = read(extra / "patients.jsonl")
    require(digest(patients) == alt["patients"], "changed patients")
    retry = [x for mode in run.MODES for x in read(extra / (mode + ".jsonl"))]
    continuations = read(extra / "continuations.jsonl")
    require(
        digest(retry) == alt["front"] and digest(continuations) == alt["followup"],
        "different adaptive replay",
    )
    eligible = {
        (r["choice"], r["seed"]): r
        for r in retry
        if r["stopped"] == "regroup-at-outer-edge"
    }
    later = []
    for r in continuations:
        o = conditions[r["plan"]]
        later.append(
            compact(r, o, trial["plans"][o["policy"]], eligible[r["choice"], r["seed"]])
        )
    for x in retry:
        old = pairs["signal", x["choice"], x["seed"]]
        if (
            x["status"]
            or not x["clear"]
            and len(set(limits.halves(x["occupants"], x["dead"], x["clear"]))) > 1
            or any(x[k] != old[k] for k in ("dead", "clear", "full", "stopped"))
        ):
            examples.append(x)
    return {
        "version": run_data,
        "patients": patients,
        "adaptive": alt,
        "efforts": [gate_row(r) for r in retry],
        "later": later,
        "controls": proof,
        "summary": summary,
        "traces": traces,
        "gates": combined,
        "examples": examples,
    }


def adaptive_report(parts):
    first = [x for x in parts["gates"] if x["stage"] == "signal"]
    front = parts["efforts"]
    require(
        len(front) == 1536
        and [(x["choice"], x["seed"]) for x in front]
        == [(x["choice"], x["seed"]) for x in first],
        "different adaptive selection",
    )
    cases = parts["later"]
    expected = [
        (r["choice"], r["seed"], p)
        for r in front
        if r["stopped"] == "regroup-at-outer-edge"
        for p in adapt.OPTIONS
    ]
    require(
        [(r["choice"], r["seed"], r["plan"]) for r in cases] == expected,
        "missing new regroup",
    )
    symptoms = {(x["choice"], x["seed"]): x for x in parts["patients"]}
    require(len(symptoms) == len(parts["patients"]), "duplicate pending handoff")
    expected_unresolved = [
        (r["choice"], r["seed"])
        for r in front
        if r["stopped"] != "regroup-at-outer-edge"
        and len(set(limits.halves(r["occupants"], r["dead"], r["clear"]))) > 1
    ]
    require(set(symptoms) == set(expected_unresolved), "unobserved patient")
    for row in front:
        v = symptoms.get((row["choice"], row["seed"]))
        if v:
            require(
                v["prefix"] == row["prefix"]
                and v["at"] == row["at"]
                and all(q["scheduled"] > v["at"] for q in v["patients"]),
                "backdated recovery",
            )
    breakdown = {}
    for mode in run.MODES:
        pair = [
            (a, b) for a, b in zip(first, front, strict=True) if b["choice"] == mode
        ]
        new = [b for a, b in pair]
        pending = [
            x
            for x in new
            if len(set(limits.halves(x["occupants"], x["dead"], x["clear"]))) > 1
        ]
        open_ends = [x for x in pending if x["stopped"] != "regroup-at-outer-edge"]
        status = {
            (x["choice"], x["seed"]): x
            for x in parts["examples"]
            if x["stage"] == "adaptive"
        }

        def stable(r, mode=mode, status=status):
            return bool(status.get((mode, r["seed"]), {}).get("stable"))

        require(
            all((mode, r["seed"]) in status or r["dead"] for r in open_ends),
            "missing unresolved witness",
        )
        group = {}
        for plan in adapt.OPTIONS:
            table = {
                x["seed"]: x for x in cases if x["plan"] == plan and x["choice"] == mode
            }
            ranges = []
            for j in range(len(MARKS) + 1):
                interval = [
                    (
                        table[r["seed"]]["parts"][j]
                        if r["seed"] in table
                        else limits.halves(r["occupants"], r["dead"], r["clear"])
                    )
                    for r in new
                ]
                ranges.append(
                    [str(F(sum(v), 1024)) for v in zip(*interval, strict=True)]
                )
            group[plan] = ranges
        breakdown[mode] = {
            "stablePatients": sum(
                len(q["patients"]) for (m, _), q in symptoms.items() if m == mode
            ),
            "unseenPatients": sum(
                not p["options"]
                for (m, _), q in symptoms.items()
                if m == mode
                for p in q["patients"]
            ),
            "noActingMember": sum(
                not q["able"] for (m, _), q in symptoms.items() if m == mode
            ),
            "entered": sum(r["full"] for r in new),
            "safe": sum(r["clear"] for r in new),
            "pending": len(pending),
            "further": len(open_ends),
            "stable": sum(stable(r) for r in open_ends),
            "eligible": len(pending) - len(open_ends),
            "losses": sum(bool(r["dead"]) for r in new),
            "gaps": sum(bool(r["gaps"]) for r in new),
            "gained": sum(not a["clear"] and b["clear"] for a, b in pair),
            "lost": sum(a["clear"] and not b["clear"] for a, b in pair),
            "newDeath": sum(not a["dead"] and bool(b["dead"]) for a, b in pair),
            "avoidedDeath": sum(bool(a["dead"]) and not b["dead"] for a, b in pair),
            "bounds": group,
        }
    return {"roles": breakdown, "continuations": aggregate(cases), "count": len(cases)}


def overview(parts):
    cases = parts["summary"]
    version = parts["version"]
    counts = Counter((r["choice"], r["seed"], r["plan"]) for r in cases)
    _prior, expected = run.eligible()
    require(
        set(counts) == {(m, n, k) for m, n in expected for k in version["order"]}
        and set(counts.values()) == {1},
        "incomplete pair table",
    )
    index = {(r["choice"], r["seed"], r["plan"]): r for r in cases}
    for r in parts["traces"]:
        require(
            digest(r) == index[r["choice"], r["seed"], r["plan"]]["witness"],
            "example not observed",
        )
    for m, n in expected:
        pair = [index[m, n, k] for k in ("silence", "silenceSlot")]
        a, b = pair
        require(
            a["at"] == b["at"] + 600
            and all(
                a[k] == b[k]
                for k in ("hp", "stop", "entered", "withdrawn", "falls", "dead")
            ),
            "ritual compared across a changed scene",
        )
    return {
        "parent": run.edition.BASE,
        "rankEligible": False,
        "heldOpen": len(expected),
        "journeys": len(cases),
        "program": {k: sha((HERE / k).read_bytes()) for k in PROGS},
        "measurements": {k: digest(v) for k, v in parts.items()},
        "guards": check_gates(parts["gates"]),
        "adaptive": adaptive_report(parts),
        "limits": limits.combine(parts["gates"], cases, MARKS),
        "conditions": aggregate(cases),
        "supply": supply.study(supply.catalog()),
        "probability": exact.compute(),
    }


BLOBS = ("patients", "summary", "traces", "gates", "examples", "efforts", "later")
META = ("version", "controls", "adaptive")


def generate(work):
    require(not work.is_relative_to(ROOT), "external output required")
    parts = validate(work)
    info = overview(parts)
    for key in BLOBS:
        write(work / "public" / (key + ".jsonl"), run.old.lines(parts[key]))
    for key in META:
        write(work / "public" / (key + ".json"), encode(parts[key]))
    write(
        work / "public" / "overview.json",
        (
            json.dumps(info, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
        ).encode(),
    )
    return info


def verify(work=REPORT):
    parts = {key: read(work / (key + ".jsonl")) for key in BLOBS}
    for key in META:
        parts[key] = json.loads((work / (key + ".json")).read_bytes())
    info = overview(parts)
    require(
        info == json.loads((work / "overview.json").read_bytes()),
        "changed implementation or numbers",
    )
    return info


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("--work", type=Path)
    args = p.parse_args()
    answer = generate(args.work.resolve()) if args.work else verify()
    print(answer["journeys"], answer["guards"]["movement-signal"])
