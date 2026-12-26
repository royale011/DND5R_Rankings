"""Reconstruct the lookout, the deadline, arrival, assistance and surrender of cargo."""

from . import attempt_coast as coast
from . import attempt_follow as follow
from . import backup_battle as battle
from . import grid_policy as grid
from . import split_audit as field
from .backup_battle import BARD, GUIDE, WIZ
from .contest_audit import DD, ENTRY, NIGHT, PADS, distance
from .field_profiles import require

raid = field.raid
IN = [-215, -380, 0]
OUT = [215, 380, 0]
LOOK = ("observe", "standard")
CLAIM = ("signal", "advance", "missed")


def opening(mode, ref, q, r):
    w = q["world"]
    cfg = w["situation"]
    b = r["battle"]
    x = r["backup"]
    k = r["knowledge"]
    require(
        r["rankEligible"] is False
        and r["mode"] == mode
        and r["label"] == q["label"]
        and r["seed"] == w["seed"]
        and r["roster"] == ["Ref" if ref else "Wizard", "Guard", "Bard", "Guide"]
        and x["order"] == cfg["backup"]
        and x["policyAtStart"] == cfg["formation"]
        and all(
            cfg[n] == b[n]
            for n in ("strategy", "form", "focus", "casualties", "formation")
        )
        and b["shape"] is None
        and r["relief"]["plan"] == cfg["rescue"] == "courier"
        and r["fire"] == 1
        and len(r["victims"]) == 3
        and {v for v, t in r["victims"] if 28806 <= t < NIGHT}
        == {"pinned", "unconscious", "kitchen"},
        "different contract",
    )
    require(
        len(x["briefing"]) == 4
        and {p for _, p, _ in x["briefing"]} == set(coast.NAMES)
        and all(
            t < r["port"]["items"][0]["taken"] and data == ([IN] if w["survey"] else [])
            for t, _, data in x["briefing"]
        ),
        "unpaid or changed briefing",
    )
    if not w["survey"]:
        raid.check_start(r, q)
    if not r["travel"]:
        require(
            ref
            and not w["survey"]
            and not r["paid"]
            and not b["combat"]
            and not b["arrival"]
            and not x["activated"]
            and not x["signal"]
            and not x["route"]
            and not r["outside"]
            and not r["relief"]["ledger"]
            and not r["relief"]["mission"]
            and r["port"]["items"][0]["mounted"] is not None
            and r["vane"] is False,
            "unknown outside route",
        )
        return
    departure = r["travel"][0][0]
    require(
        departure == x["activated"]
        and r["port"]["items"][0]["taken"] < departure
        and b["pilot"] == BARD
        and r["peer"]
        and DD in r["peer"]
        and len(b["arrival"]) == 1 + int(not ref and x["order"] == "follow")
        and b["extra"] == (WIZ if len(b["arrival"]) == 2 else None),
        "missing entrance record",
    )
    if w["survey"]:
        require(
            k["legs"] == 0
            and k["source"] is None
            and k["relay"] is None
            and not x["sensor"]
            and not x["picture"]
            and x["route"]["offset"] == IN
            and not any(t[2] == "Arcane Eye" for t in r["paid"]),
            "wrong information source",
        )
    else:
        sensor = x["sensor"]
        image = x["picture"]
        require(
            not ref
            and sensor
            and image
            and 0
            < sensor["at"]
            <= image["at"]
            == k["source"]
            < k["relay"]
            < departure
            < sensor["until"]
            == sensor["at"] + 3600
            and sensor["index"] == k["legs"]
            and k["note"] == IN
            and image["to"] == ENTRY
            and image["totalCover"]
            and [sensor["at"], WIZ, "Arcane Eye", 4, "main", sensor["id"]] in r["paid"]
            and x["route"]["basis"] == "seen-via-eye",
            "unpaid inspection or message",
        )
        path = field.grid.atlas("original", mode)["eye"]
        grid.consistent(
            sensor["index"] == len(path)
            and image["at"] - sensor["at"] == 6 * (len(path) - 1),
            "sensor travel and clock disagree",
        )
        require(
            sensor["status"]
            in (("watching", "watch-ended") if x["order"] in LOOK else ("visualized",)),
            "post-hoc monitoring",
        )


def response(mode, r, opportunities):
    x = r["backup"]
    order = x["order"]
    relay = r["relief"]
    b = r["battle"]
    log = relay["ledger"]
    mission = relay["mission"]
    if not x["gone"]:
        require(
            not (log or mission or x["signal"] or x["watchLog"] or r["outside"]),
            "phantom intervention",
        )
        return
    departure = x["activated"]
    require(
        x["gone"] == [WIZ]
        and x["route"]
        and DD in r["ready"]
        and r["slots"][0][0] == WIZ
        and r["slots"][0][1] == "Wizard"
        and len(b["arrival"]) == 1,
        "wrong reserve",
    )
    signal = None
    seen = x["watchLog"]
    if order in LOOK:
        require(
            x["sensor"] and b["combat"]["initial"][2][5] == "Arcane Eye",
            "dropped sensor",
        )
        tape = b["combat"]["tape"]
        cut = next(
            (i for i, e in enumerate(tape) if e[2] == "rejoined" and e[3] == WIZ),
            len(tape),
        )
        opportunities = [evt for evt in opportunities if evt[0] < cut]
        for i, e in enumerate(seen):
            require(
                i < len(opportunities)
                and signal is None
                and (e["index"], e["at"], e["id"]) == opportunities[i]
                and e["index"] < e["observedThrough"] <= len(b["combat"]["tape"])
                and e["at"] < x["sensor"]["until"],
                "event not observed in time",
            )
            event = tape[e["index"]]
            require(
                all(
                    v[:2] == event[:2] for v in tape[e["index"] : e["observedThrough"]]
                ),
                "signal borrowed another turn",
            )
            dark = set()
            for v in tape[: e["observedThrough"]]:
                if v[2] == "darkness":
                    dark.add(v[3])
                if v[2] == "down" or (v[2] == "save" and v[4] == "aura" and not v[9]):
                    dark.discard(v[3])
            require({z[0] for z in e["shadows"]} == dark, "missing recorded darkness")
            pos = PADS["guide" if e["id"] == GUIDE else "pilot"]
            origin = PADS["pilot"]
            clear = all(
                min(distance(z[1:], p, mode) for p in (pos, origin)) > 15
                for z in e["shadows"]
            )
            grid.consistent(
                e["feet"] == distance(pos, origin, mode) <= 5
                and tuple(e["point"]) == pos
                and clear == e["clear"],
                "invalid signal across darkness",
            )
            if clear:
                signal = e["at"]
        if signal is None:
            require(len(seen) == len(opportunities), "missed visible event")
    else:
        require(not seen, "borrowed sensor")
    require(x["signal"] == signal, "unearned alert")
    orders = [e for e in log if e["key"] == "decision"]
    t0 = b["started"]["at"]
    deadline = departure + 4 * 6
    first = r["rally"]["first"]
    require(len(orders) <= b["combat"]["round"], "extra responses")
    cause = None
    turns = {v["role"]: i for i, v in enumerate(b["combat"]["order"])}

    def prior_to_wizard(actor):
        role = {
            BARD: "pilot",
            GUIDE: "guide",
            WIZ: "second",
            raid.DRAGON: raid.DRAGON,
        }.get(actor, "Darkmantles")
        return turns[role] < turns["second"]

    source = b["combat"]["tape"][seen[-1]["index"]][1] if signal is not None else None
    for i, e in enumerate(orders):
        t = e["at"]
        inputs = e["inputs"]
        require(
            not cause
            and t == t0 + 6 * i
            and (
                not first
                or (
                    t < first["at"]
                    or t == first["at"]
                    and not prior_to_wizard(first["caster"])
                    or first["caster"] == WIZ
                    and t == first["at"]
                )
            )
            and inputs
            == {
                "order": order,
                "now": t,
                "departed": departure,
                "firstBack": False,
                "sawHarm": signal is not None
                and (signal < t or signal == t and prior_to_wizard(source)),
                "route": True,
                "ready": True,
                "slots": 5 - int(bool(x["sensor"])),
            },
            "wrong or leaked meeting state",
        )
        if order == "stay":
            expected = "separate"
        elif inputs["sawHarm"]:
            expected = "signal"
        elif order == "cover" and t >= deadline - 6:
            expected = "advance"
        elif order in ("standard", "overdue") and t > deadline:
            expected = "missed"
        else:
            expected = "waiting"
        require(e["reason"] == expected, "invalid decision")
        if expected in CLAIM:
            cause = expected
    require(bool(mission) == bool(cause), "unexpected launch")
    if mission:
        require(
            mission["reason"] == cause
            and mission["id"] == WIZ
            and mission["to"] == ENTRY
            and mission["decided"] == orders[-1]["at"]
            and tuple(mission["point"]) == PADS["second"],
            "changed rescue plan",
        )
    elif not first:
        require(
            order != "standard" or len(orders) == b["combat"]["round"],
            "missing opportunity",
        )


def intervention(r, mode, multiple=False):
    """The storage keys bind native payments and transfers; no help is inferred from proximity."""
    relief = r["relief"]
    mission = relief["mission"]
    b = r["battle"]
    ledger = [e for e in relief["ledger"] if e["key"] != "decision"]
    actual = {e[3]: e for e in r["outside"]}
    require(len(actual) == len(r["outside"]) == len(ledger), "missing follow-up")
    transfers = set()
    jump = []
    volunteers = set()
    for x in ledger:
        name = x["key"]
        token = x.get("id", x.get("action"))
        require(token in actual and mission, "missing action")
        t, who, op, _, moves = actual.pop(token)
        require(
            t == x["at"]
            and op == "split-" + ("stabilize" if name == "medicine" else name)
            and who == (x["who"] if name == "accept" else WIZ),
            "different follow-up",
        )
        n, left = divmod(t - b["started"]["at"], 6)
        require(left == 0 and n >= 0, "not during the battle")
        if name == "jump":
            inward = not jump
            require(
                len(jump) < 2
                and x["ids"][0] == WIZ
                and x["rank"] >= 4
                and x["to"] == (ENTRY if inward else "cove")
                and (
                    x["ids"] == [WIZ]
                    or (not inward and len(x["ids"]) == 2 and x["ids"][1] in volunteers)
                )
                and (
                    t == mission["decided"]
                    if inward
                    else t >= jump[0]["at"] + 6 and not jump[0]["obstructed"]
                ),
                "invalid transfer",
            )
            grid.consistent(
                x["offset"] == (IN if inward else OUT)
                and field.grid.span(x["offset"], mode) == x["feet"] <= 500
                and x["obstructed"] == (inward and field.on_entry(x, PADS["second"]))
                and (inward or not x["occupants"]),
                "incorrect destination",
            )
            if x["obstructed"]:
                require(
                    not moves
                    and len(x["rolls"]) == 4
                    and all(1 <= v <= 6 for v in x["rolls"]),
                    "missing collision",
                )
            else:
                require(
                    not x["rolls"]
                    and all(
                        any(
                            t[0] == p
                            and t[1:3]
                            == (["cove", ENTRY] if inward else [ENTRY, "cove"])
                            for t in moves
                        )
                        for p in x["ids"]
                    ),
                    "missing paid movement",
                )
            jump.append(x)
            continue
        require(
            jump and len(jump) == 1 and not jump[0]["obstructed"], "out-of-place action"
        )
        if name == "transfer":
            item = x["item"]
            require(
                moves == [[item, ENTRY, ENTRY, x["from"], WIZ]],
                "unsupported change of carrier",
            )
            transfers.add((t, x["from"], WIZ, field.GEMS.index(item)))
            event = ["handover", WIZ, x["from"], item]
        elif name == "medicine":
            require(
                x["stable"] == (x["face"] + x["mod"] >= 10) and 1 <= x["face"] <= 20,
                "unproved stabilization",
            )
            event = ["rescue-check", WIZ, x["target"], x["face"], x["mod"]]
        elif name == "accept":
            require(
                (multiple or not volunteers)
                and who not in volunteers
                and who in (BARD, GUIDE),
                "duplicate consent",
            )
            volunteers.add(who)
            event = ["volunteer", who, WIZ]
        else:
            require(
                name == "detach"
                and any(
                    e[:4] == [n + 1, WIZ, "detach", WIZ] for e in b["combat"]["tape"]
                ),
                "unsupported action",
            )
            continue
        require([n + 1, who, *event] in b["combat"]["tape"], "unobserved response")
    require(not actual, "unmatched actions")
    if mission:
        require(
            jump
            and mission["state"]
            == (
                "blocked"
                if jump[0]["obstructed"]
                else "inside" if len(jump) == 1 else "back"
            )
            and (
                len(jump) == 1
                or mission["passengers"] == jump[1]["ids"]
                and mission["returned"] == jump[1]["at"]
            ),
            "unfinished transfer",
        )
    by = field.cargo(r)
    return {
        "jumps": jump,
        "point": PAD if jump else None,
        "pile": None,
        "handoffs": transfers,
        "delivered": bool(by),
        "couriers": by,
    }


PAD = PADS["second"]


def trip(mode, r, proof):
    b = r["battle"]
    there = set()
    for i, (t, actor, other, to, rank, feet, delta) in enumerate(r["travel"]):
        inside = i < len(b["arrival"])
        require(
            (actor, other) in ((BARD, GUIDE), (WIZ, "cleric"))
            and rank >= 4
            and to == (ENTRY if inside else "cove"),
            "unbound transfer",
        )
        grid.consistent(
            delta == (IN if inside else OUT)
            and field.grid.span(delta, mode) == feet <= 500,
            "incorrect range",
        )
        if inside:
            v = b["arrival"][i]
            require(
                (v["at"], v["id"], v["partner"]) == (t, actor, other)
                and not there.intersection([actor, other]),
                "wrong arrivals",
            )
            grid.consistent(
                tuple(v["caster"]) == PADS["second" if i else "pilot"]
                and tuple(v["companion"]) == PADS["guard" if i else "guide"]
                and distance(v["caster"], v["companion"], mode) == 5,
                "changed landing",
            )
            there.update([actor, other])
        else:
            require({actor, other} <= there, "retired traveller")
            there -= {actor, other}
    for j in proof["jumps"]:
        if not j["obstructed"]:
            if j["to"] == "cove":
                require(set(j["ids"]) <= there, "unconfirmed passenger")
                there -= set(j["ids"])
            else:
                require(not there.intersection(j["ids"]), "double entry")
                there.update(j["ids"])
    require(
        there == {z[0] for z in r["slots"] if z[6] not in coast.shore.SHELTER},
        "missing participant",
    )


def inspect(mode, ref, q, r, *, collapse=False, gesture=False, multiple=False):
    opening(mode, ref, q, r)
    require(("gestures" in r) == gesture, "unverified communication mode")
    require(not multiple or gesture, "unbound permission")
    proof = intervention(r, mode, multiple)
    raid.check_payment(r, relief=proof)
    raid.check_items(r, relief=proof)
    trip(mode, r, proof)
    if r["backup"]["gone"]:
        ops = battle.inspect(mode, r, proof, collapse=collapse, gesture=gesture)
    else:
        ops = []
        if not q["world"]["survey"]:
            raid.check_trip(r, mode, relief=proof)
        raid.check_fight(
            r, mode, relief=proof, horizon=30, examinations=coast.medical(r)[0]
        )
    response(mode, r, ops)
    require(
        not follow.air(r["battle"]["combat"])[0] or coast.condition(r).gap,
        "lost active effect",
    )
    return coast.settle(r)
