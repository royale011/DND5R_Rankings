"""Per-objective decisions for bounded native runs, independent of the old driver."""

from fractions import Fraction

from . import day_evidence as days
from . import steading_reassessment as steading
from .mission_plan import WEIGHTS
from .validation import digest

PARTY = ("wizard", "cleric", "warlock", "rogue")


def need(ok, message):
    if not ok:
        raise ValueError(message)


def verdict(day, values, proof):
    """Keep the full denominator. A missing term contributes neither a loss nor a win."""
    weights = {k: Fraction(w) / 100 for k, w in WEIGHTS[day].items()}
    need(values.keys() == weights.keys() and sum(weights.values()) == 1, "missing task part")
    need(all(v is None or type(v) is bool for v in values.values()), "invalid part result")
    earned = sum((w for k, w in weights.items() if values[k]), Fraction())
    pending = sum((w for k, w in weights.items() if values[k] is None), Fraction())
    return {
        "parts": values,
        "lower": str(earned),
        "upper": str(earned + pending),
        "value": None if pending else str(earned),
        "proof": proof,
        "rankEligible": False,
    }


def movement(row):
    """Reconcile every original enrollee with actual transfers, including the passenger."""
    places = {id: "outside" for id in PARTY}
    transfers = {id: [] for id in PARTY}
    prior = 0
    for e in row["moves"]:
        ids = e["ids"]
        need(
            len(ids) in (1, 2)
            and len(set(ids)) == len(ids)
            and set(ids) <= set(PARTY)
            and set(ids) == set(e["vital"]),
            "unknown, duplicate or missing passenger",
        )
        need(
            e["event"].startswith("e")
            and e["index"] + 1 == int(e["event"][1:]) > prior
            and e["mover"] == ids[0]
            and {e["from"], e["to"]} in ({"outside", "ramp"}, {"ramp", "fort"}),
            "unbound transfer",
        )
        prior = int(e["event"][1:])
        for id in ids:
            need(
                places[id] == e["from"] and (not transfers[id] or e["at"] >= transfers[id][-1]["at"]),
                "broken route",
            )
            places[id] = e["to"]
            transfers[id].append(e)
    return transfers


def check_load(history, e, patient):
    if patient == e["mover"]:
        return "self"
    carrier = e["mover"]
    grip = [x for x in history if x["action"] in ("lift", "set-down") and x["id"] == patient]
    need(grip and grip[-1]["action"] == "lift", "missing lift")
    lift = grip[-1]
    need(
        lift["actorId"] == carrier
        and lift["main"] == 1
        and lift["index"] < e["index"]
        and lift["at"] <= e["at"]
        and 0 < lift["totalLb"] <= lift["dragLimit"] == 2 * lift["carryLimit"]
        and lift["mode"] == ("drag" if lift["totalLb"] > lift["carryLimit"] else "carry"),
        "unpaid or impossible load",
    )
    return carrier


def mountain(row):
    transfers = movement(row)
    first, end = row["first"], row["end"]
    need(
        first["at"] == min(end["at"], 110) and not end["active"] and (first["active"] or first == end),
        "different continuation",
    )
    need(
        all(
            a["index"] < b["index"] and a["at"] <= b["at"] for a, b in zip(row["history"], row["history"][1:])
        ),
        "disordered history",
    )
    need(
        all(e["index"] < end["historyThrough"] and e["at"] <= end["at"] for e in row["history"])
        and all(e["index"] < end["historyThrough"] and e["at"] <= end["at"] for e in row["moves"]),
        "late movement",
    )
    need(
        0 < first["historyThrough"] <= end["historyThrough"]
        and all(
            e["at"] <= first["at"] if e["index"] < first["historyThrough"] else e["at"] >= first["at"]
            for e in row["history"] + row["moves"]
        ),
        "invalid observation boundary",
    )
    proof = {}
    for name, cut in [("at110", first), ("throughStop", end)]:
        actors = cut["actors"]
        need(
            tuple(a["id"] for a in actors) == PARTY
            and all(type(a["dead"]) is bool and type(a["stable"]) is bool for a in actors),
            "changed party or life state",
        )
        entrance, exit = cut["native"]["entrance"], cut["native"]["withdrawal"]
        need(tuple(entrance["originalActors"]) == PARTY, "changed enrolment")
        events = [h for h in row["history"] if h["index"] < cut["historyThrough"]]
        entered, back, assisted, outside = {}, {}, {}, []
        for a in actors:
            id = a["id"]
            steps = [e for e in transfers[id] if e["index"] < cut["historyThrough"]]
            zone = steps[-1]["to"] if steps else "outside"
            need(a["at"] == zone and (zone == "outside") == (a["point"] <= 20), "wrong location")
            personal = [h for h in events if h["id"] == id]
            halls = [h for h in personal if h["action"] == "reached-west-hall"]
            need(len(halls) <= 1, "duplicate entrance")
            if halls:
                hall = halls[0]
                inbound = [m for m in steps if m["index"] < hall["index"]]
                need(
                    inbound
                    and inbound[-1]["to"] == "fort"
                    and any(
                        h["action"] == "passed-door"
                        and h["widthFeet"] == 8
                        and h["at"] == inbound[-1]["at"]
                        and h["step"] == inbound[-1]["step"]
                        and inbound[-1]["index"] < h["index"] < hall["index"]
                        for h in personal
                    ),
                    "no matching passage through the door",
                )
                entered[id] = hall["at"]
            if not steps or zone != "outside":
                continue
            move = steps[-1]
            arrivals = [
                h
                for h in personal
                if h["action"] == "withdrew"
                and h["at"] == move["at"]
                and h["step"] == move["step"]
                and h["index"] > move["index"]
            ]
            if not arrivals:
                continue
            need(len(arrivals) == 1 and move["vital"][id]["dead"] is False, "invalid return")
            h = arrivals[0]
            via = check_load([x for x in events if x["index"] < move["index"]], move, id)
            need(via == h["via"], "wrong carrier")
            if via != "self":
                need(
                    any(
                        x["action"] == "movement"
                        and x["step"] == move["step"]
                        and x["id"] == via
                        and id in x["passengers"]
                        and x["feet"] > 0
                        and x["cost"] <= x["budget"] + 1e-8
                        for x in events
                    ),
                    "no carrier movement",
                )
                assisted[id] = via
            back[id] = move["at"]
            outside.append(move["index"])
        need(entered == entrance["arrivals"] and back == exit["arrivals"], "unwitnessed arrival")
        complete = len(entered) == 4
        need(
            not back
            or complete
            and min(outside) > max(e["index"] for e in events if e["action"] == "reached-west-hall"),
            "premature retreat",
        )
        safe = (
            complete
            and len(back) == 4
            and all(not a["dead"] and (a["hp"] > 0 or a["stable"]) for a in actors)
        )
        if not cut["gaps"]:
            need(entrance["met"] is complete and exit["met"] is safe, "inconsistent native checkpoint")
        need(not cut["finished"] or safe and cut["stop"] == "all-four-withdrew", "invalid completion")
        proof[name] = {
            "at": cut["at"],
            "allReached": complete,
            "returned": len(back),
            "safe": safe,
            "deaths": [a["id"] for a in actors if a["dead"]],
            "carried": assisted,
        }
    final = proof["throughStop"]
    need(not proof["at110"]["allReached"] or final["allReached"], "lost entrance evidence")
    proof.update(
        stop=end["stop"],
        lastRound=end["round"],
        gaps=end["gaps"],
        lastCrossing=max(back.values()) if len(back) == 4 else None,
        confirmedAt=end["through"] if end["finished"] else None,
    )
    # An 80-round implementation limit is not a task deadline. Never promise
    # later revival or silently assume it impossible. An early cutoff is not a loss.
    return verdict(
        "1E",
        {"entrance": True if final["allReached"] else None, "withdrawal": True if end["finished"] else None},
        proof,
    )


def giant(row):
    audited = steading.audit(row)
    need(row["limit"] == 14430 and row["at"] <= row["limit"], "wrong 3A horizon")
    values, witnesses, roster = {}, {}, set()
    for force, limit, start in zip(row["forces"], (4830, 10230), (1, 3), strict=True):
        id, members = force["id"], set(force["members"])
        need(
            members == {f"u11-{kind}-{num:02d}" for num in (start, start + 1) for kind in ("hill", "ogre")}
            and len(force["members"]) == 4
            and not roster & members
            and set(force["passed"]) <= members,
            "changed or overlapping forces",
        )
        roster.update(members)
        signals = [e for e in row["recorded"] if e["subject"] == id and e["field"] == "march"]
        if not force["halted"] and not force["passed"]:
            need(not signals, "unconfirmed interruption")
            values[id] = False if row["at"] >= limit and not row["material"] else None
            continue
        # In this binding a halt is terminal (all registered members dead
        # before the line). Passage by even one member is irreversible.
        (e,) = signals
        need(e["at"] <= row["at"], "interception after observation")
        values[id] = force["halted"] and e["at"] < limit
        witnesses[id] = e["event"]
    receipt = row["receipt"]
    if receipt:
        end = row["atClose"]
        need(
            end["alive"]
            and end["opened"]
            and end["authorized"] == [receipt["itemId"]]
            and end["point"] == receipt["point"]
            and end["holder"] is None
            and [a[0] for a in end["changes"]] == ["take", "drop"]
            and end["changes"][0][1] <= end["changes"][1][1] <= receipt["at"] <= row["at"],
            "lost map or unmatched presentation",
        )
        witnesses["locator"] = row["assessed"]["parts"][1]["witness"]
    values["locator"] = True if receipt else False if audited["unopenedAtDeadline"] else None
    out = verdict(
        "3A",
        values,
        {
            "events": witnesses,
            "clock": row["at"],
            "closed": row["closed"],
            "reason": [g["reason"] for g in row["material"]],
            "unopened": audited["unopenedAtDeadline"],
            "custody": [x[0] for x in row["atClose"]["changes"]],
            "trace": row["eventsSha256"],
        },
    )
    if audited["fixtureResult"] is not None:
        need(out["value"] == audited["fixtureResult"], "changed verified task result")
    return out


def encounter(day, row):
    need(day in ("3D", "4B") and row["report"]["rankEligible"] is False, "wrong day scope")
    picks = days.DAYS[day][0].PICKS
    need(
        [(r["id"], r["level"]) for r in row["roster"]]
        == [(s.split(":")[0], int(s.split(":")[1])) for s in picks],
        "changed adventurers",
    )
    events, deadline = days.check_trace(day, row)
    verify = days.verify_breach if day == "3D" else days.verify_parley
    evidence, details = verify(row, events, deadline)
    weights = {k: Fraction(w) for k, w in WEIGHTS[day].items()}
    need(deadline and evidence, "requires complete observation")
    days.task_result(day, weights, row, evidence, deadline)
    proof = {"events": {k: v[1] for k, v in evidence.items()}, "roster": digest(row["roster"])}
    if day == "3D":
        proof.update(
            openingSeconds=details["openingSeconds"],
            protection=details["actualProtection"],
            finalGuards=details["lastRiteProtection"],
            completedScreens=details["screenCompletions"],
            interruptions=details["interruptionEvents"],
            openerDamage=details["openerDamage"],
            entered=len(details["enteredD1"]),
            returned=len(details["returnedD1"]),
            alive=details["survived"],
            dropped=details["automaticDrops"],
            folded=details["truePhysicalClosure"],
        )
    else:
        offers = [e for e in events if e["adapterId"] == "offer-bond"]
        checks = [n for n in details["willingness"] if n["check"]]
        secured = row["case"]["bringBonds"]
        need(
            len(offers) == (2 if secured else 0) and len(checks) == (0 if secured else 4),
            "unearned guarantees or missing Influence checks",
        )
        proof.update(
            releasedBy=details["releaseBy"],
            prepared=details["wizardActuallyPreparedKnock"],
            paidKnock=len(details["paidKnock"]),
            persuasion=len(checks),
            passed=sum(n["check"]["passed"] for n in checks),
        )
    return verdict(day, {k: v[0] for k, v in evidence.items()}, proof)
