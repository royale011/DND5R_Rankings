"""Check custody, payment, interrupted objectives, life and book clocks on the same replay."""

from collections import Counter

from . import legion_checks, roving, roving_alert, roving_audit, soul_days
from .chain_catalog import require
from .handoff_audit import draw
from .rejoin_field import due


def verify_early(v):
    q = v["q"]
    if not q.get("boost"):
        require(not any(s[2] == "cast-aid" for s in v["spells"]), "unpaid start")
        return
    who = "cleric"
    rank = q["boost"]
    names = [s[0] for s in v["actors"] if s[0] != q["omit"]]
    tick, id_, action, targets, paid, source = v["payment"]
    require(
        (tick, id_, action, targets, paid) == (6, who, "main", names, rank)
        and "prepared" in source
        and "Aid" in source,
        "invalid payment",
    )
    require(
        [x for x in v["spells"] if x[2] == "cast-aid"]
        == [[6, who, "cast-aid", rank, "slot", None]],
        "repeated spell",
    )
    (event,) = v["invested"]
    require(
        event["at"] == 6
        and event["end"] == 28806 > v["at"]
        and event["actor"] == who
        and event["targets"] == names
        and event["amount"] == 5 * (rank - 1),
        "unpriced duration",
    )
    changes = {a["id"]: a for a in event["covered"]}
    require(
        len(changes) == len(event["covered"]) == 3 and list(changes) == names,
        "wrong recipients",
    )
    maxima = {}
    for k, a in enumerate(v["final"]):
        name = a["id"]
        natural = (
            (6 if name == "wizard" else 8)
            + (q["level"] - 1) * (6 if name == "wizard" else 7)
            + 2
        )
        maxima[name] = natural + (event["amount"] if name in names else 0)
        require(
            a["maxHp"] == maxima[name] and 0 <= a["hp"] <= a["maxHp"],
            "max not preserved",
        )
        if name in changes:
            x = changes[name]
            require(
                x["before"]["hp"] == x["before"]["maxHp"] == natural
                and x["after"]["hp"] == x["after"]["maxHp"] == maxima[name],
                "temporary buffer",
            )
    for at, i, source, damage, before, after, bound in v["injury"]:
        require(
            6 <= at <= v["at"]
            and maxima[i] == bound
            and 0 <= after <= before <= bound
            and damage >= before - after,
            "unbound injury",
        )


def verify_anchor(v, before):
    if v["q"].get("boost") or v["q"].get("lower"):
        return
    if v["q"].get("first") and not before["stop"]:
        require(
            not v["branch"]
            and all(
                before["start"][k] == v["start"][k] for k in ("at", "actors", "cause")
            )
            and before["research"] == v["research"],
            "different start before advice",
        )
        return
    if before["stop"] is None:
        # The address and action stamps include the child edition. Compare
        # the underlying payments, attacks, clocks, assignment and outcomes.
        ignored = {
            "q",
            "code",
            "driver",
            "earlier",
            "stamp",
            "preCourt",
            "approachStamp",
            "start",
        }
        require(
            not v["branch"]
            and {k: x for k, x in before.items() if k not in ignored}
            == {k: v[k] for k in before if k not in ignored}
            and all(
                before["start"][k] == v["start"][k] for k in ("at", "actors", "cause")
            )
            and v["earlier"]["arrivals"] == before["earlier"]["arrivals"],
            "changed established case",
        )
        return
    t = v["branch"][0]
    require(
        t["at"] == before["at"]
        and t["actors"] == before["actors"]
        and t["positions"] == before["final"]
        and t["key"] == before["key"]
        and t["alert"] == before["alert"],
        "different rescue",
    )
    for k in (
        "salvos",
        "care",
        "foe",
        "scuffle",
        "responses",
        "spells",
        "retrieval",
        "shots",
        "terms",
        "urn",
    ):
        require(v[k][: len(before[k])] == before[k], "changed prefix " + k)
    if t["stage"] == "last":
        require(not any(z["hp"] for z in t["positions"]), "unearned emergency")
    if t["stage"] == "white":
        require(
            not t["positions"][0]["hp"]
            and t["key"]["at"] == "white35-rim"
            and t["key"]["holder"] is None,
            "no white rescue",
        )


def people(v):
    return {p["id"]: p for p in v["final"]}


def check_care(v):
    turns = set()
    for t, g, op, ch, target, rank in v["turns"]:
        if ch in ("main", "bonus"):
            require((t, g, ch) not in turns, "reused action")
            turns.add((t, g, ch))
    caretakers = Counter(
        (x[0], x[1], x[4])
        for x in v["turns"]
        if x[2] == "bind-wounds" and x[3] == "main"
    )
    examined = Counter()
    for e in v["treatment"]:
        z = e["kind"]
        if z == "attended":
            examined[e["at"], e["actor"], e["target"]] += 1
            r = e["roll"]
            if e["prior"] == "dying":
                require(
                    type(r) is int
                    and 1 <= r <= 20
                    and e["status"] == ("stable" if r + e["mod"] >= 10 else "dying"),
                    "incorrect Medicine",
                )
            else:
                require(
                    r is None and e["prior"] == e["status"] in ("dead", "stable"),
                    "free cure",
                )
        elif z == "kept-watch":
            require(
                e["patients"]
                and 0 <= e["at"] - e["since"] <= 14400
                and (
                    e["book"] == e["oldLevel"]
                    or v["q"]["quietClock"]
                    or v["stop"] == "alert"
                    and e["at"] == v["at"] == 14412
                ),
                "ignored hazard",
            )
        else:
            require(z == "stable-recovery" and e["amount"] == 1, "untested recovery")
    require(examined == caretakers, "unpriced examination")
    if v["stop"] == "requested":
        require(
            v["communications"][-1]["at"] == v["at"]
            and v["communications"][-1]["received"]
            and not v["passed"],
            "unearned rescue",
        )
    if v["stop"] == "alert":
        require(
            v["at"] == 14412
            and v["alert"]["book"] == 1
            and not v["passed"]
            and not v["q"]["quietClock"],
            "bypassed check",
        )
    if v.get("rests"):
        one, two = v["branch"][-2:]
        require(
            v["q"]["breathe"]
            and one["stage"] == "rest"
            and two["stage"] == "recovery"
            and two["at"] == one["at"] + 3600
            and one["alert"]["project"] + 1 == two["alert"]["project"]
            and two["hd"][0] <= one["hd"][0]
            and one["actors"][1:] == two["actors"][1:]
            and len(v["rests"]) == 1,
            "free rest",
        )
        awake = [
            z["id"] for z in one["positions"] if z["at"] == "area31" and z["hp"] > 0
        ]
        require("wizard" in awake and len(awake) > 1, "no lookout")
    for phase in v["phases"]:
        if phase.get("backup"):
            matches = [
                x
                for x in v["spells"]
                if x[1:]
                == [
                    "wizard",
                    "cast-dispel-magic",
                    phase["backup"],
                    "slot",
                    phase["name"],
                ]
            ]
            require(
                len(matches) == 1
                and any(
                    0 < t - matches[0][0] <= 60 and g == phase["name"] and adv
                    for t, w, g, mod, floor, faces, adv, n in v["rolls"]
                ),
                "missing dispel",
            )


def gates(v):
    q = v["q"]
    require(
        len(v["halted"]) == len({s[2] for s in v["rolls"] if s[-1] >= 15})
        and bool(v["proof"]) == v["passed"],
        "changed result",
    )
    if not roving.first(v):
        require(not v["passed"] and not v["boundary"], "incomplete crossing")
        return
    t = roving.first(v)[0]
    b = v["boundary"][0]
    group = q["detail"]
    require(
        t == b["at"]
        and b["rolled"]
        and not b["covering"]
        and b["called"] == bool(group["people"]),
        "different patrol",
    )
    crossed = [r[1] for r in v["receipts"] if r[2] == "cross-black" and r[5] == "g31"]
    seen = {
        e["target"]
        for e in v["treatment"]
        if e["kind"] == "attended" and e["status"] == "dead"
    }
    excluded = seen | {g for when, what, g, *_ in v["urn"] if what == "urn-dust"}
    require(
        crossed == [i for i in roving_audit.RETURNERS if i not in excluded],
        "missing survivor",
    )
    if (
        not due(v)
        and not excluded
        and not b["level"]
        and group["kind"] != "led"
        and not v.get("coaching")
    ):
        soul_days.check_end(v)
    else:
        # A first level of book alert changes the table. This control only
        # reuses a previously materialised column when the new draw agrees.
        e = roving_alert.Occasion(
            "party", "g31-g33", t, "hall", "outpost", b["level"], b["level"], True
        )
        draw = roving_alert.draw(e, q["level"], q["seed"])
        if b["level"]:
            require(
                b["level"] == 1
                and q["quietClock"]
                and draw["detail"] == group["kind"] == "Wight"
                and len(v["visitors"]) == 1,
                "different redraw",
            )
        if group["kind"] == "led":
            require(draw["kind"] == "thayan", "wrong party")
        require(
            len(v["visitors"])
            == len(group["people"])
            == len(v["boundary"]) - (2 if b["called"] else 1),
            "fresh patrol",
        )
        for g, r, m in zip(
            group["people"], v["visitors"], v["boundary"][2:], strict=True
        ):
            require(
                g["id"] == r["id"] == m["actor"]
                and r["maxHp"] == (legion_checks.HP | {"Evoker": 66})[g["type"]]
                and m["at"] == t + 6
                and m["feet"] == 30
                and m["point"] == "bend34",
                "different visitors",
            )
        if due(v):
            cue = v["boundary"][1]
            require(
                cue["kind"] == "footsteps"
                and cue["at"] == t
                and b["actor"] in cue["listeners"]
                and all(
                    any(row[:3] == [t, id, "cross-black"] for row in v["actions"][:j])
                    for j, (at, id, op, *_) in enumerate(v["actions"])
                    if at == t and op == "2e-dodge"
                ),
                "no approach cue",
            )
            if q.get("extra") == "arrival":
                require(
                    any(
                        z[0] >= t + 6
                        and z[2]
                        in ("fire-shortbow", "cast-eldritch-blast", "cast-fire-bolt")
                        for z in v["actions"]
                    ),
                    "ignored approach",
                )
        elif not excluded:
            roving_audit.response(v)
        if due(v):
            arrivals = {
                r[1]: r[0]
                for r in v["receipts"]
                if (r[2] == "cross-black" and r[5] == "g31") or r[2] == "entry-circle"
            }
            for at, actor, number, hits in v["salvos"]:
                if not actor.startswith("roaming-"):
                    continue
                require(
                    at >= t + 6
                    and all(
                        target in arrivals
                        and arrivals[target] < at
                        and hp > 0
                        and left == max(0, hp - amount)
                        for target, hp, amount, left, crit in hits
                    ),
                    "attack before actual arrival",
                )
            if v["passed"]:
                require(
                    all(r["dead"] or "Commoner" in r["id"] for r in v["visitors"]),
                    "unsafe entry",
                )
        elif not b["level"] and group["kind"] != "led":
            legion_checks.column(v, t)
        legion_checks.magic(v, t)
    if v["passed"]:
        require(
            v["proof"]["key"] == v["key"]["id"] == "rebel-key"
            and v["reusable"]
            and v["proof"]["custodian"] == v["key"]["holder"] == "follow-lead"
            and {
                r[1]
                for r in v["receipts"]
                if r[2] == "cross-black" and r[5] == "g33" and r[0] <= v["proof"]["at"]
            }
            == {"follow-lead", "follow-partner"},
            "no actual arrivals",
        )
    require(
        set(v["halted"]) == {s[2] for s in v["rolls"] if s[-1] >= 15},
        "unconfirmed power",
    )


def verify_support(v):
    ready = set()
    used = set()
    for e in v.get("coaching", []):
        at, gate = e["at"], e["gate"]
        token = (e["since"], e["turn"], gate)
        require(
            e["operator"] == "wizard" and e["helper"] == "warlock" and e["trained"],
            "unqualified advice",
        )
        if e["kind"] == "coach-gate":
            require(
                token not in ready
                and at == e["since"]
                and [at, "warlock", "coach", "main", "wizard", None] in v["turns"]
                and any(
                    t < at
                    and source == "wizard"
                    and action == "report"
                    and person == "warlock"
                    for t, source, action, ch, person, rank in v["turns"]
                ),
                "no paid briefing or action",
            )
            ready.add(token)
        else:
            require(
                e["kind"] == "coach-used"
                and token in ready
                and token not in used
                and 0 <= at - e["since"] < 6
                and any(
                    t == at
                    and operator == "wizard"
                    and g == gate
                    and len(faces) == 2
                    and adv
                    for t, operator, g, mod, floor, faces, adv, n in v["rolls"]
                ),
                "expired or spent advice",
            )
            used.add(token)
    require(
        used == ready and len(ready) == sum(t[2] == "coach" for t in v["turns"]),
        "mismatched aid",
    )
    draws = Counter()
    receipts = [e for e in v["receipts"] if e[2] == "disrupt"]
    for receipt, (t, operator, g, mod, floor, faces, adv, total) in zip(
        receipts, v["rolls"], strict=True
    ):
        draws[g] += 1
        q = v["q"]
        prefix = ["vault/transfer/v1", q["seed"], q["level"], g, draws[g], "arcana"]
        require(
            receipt[:4] == [t, operator, "disrupt", "main"]
            and receipt[5] == g
            and mod == {"wizard": 9, "warlock": 4}[operator]
            and floor == 1
            and faces == [draw([*prefix, i], "little") for i in range(1 + int(adv))],
            "unmatched gate",
        )

        boost = sum(
            1
            for s in v["spells"]
            if s[2] == "cast-dispel-magic" and s[5] == g and 0 <= t - s[0] <= 60
        )
        boost += sum(
            1
            for e in v.get("coaching", [])
            if e["kind"] == "coach-used" and e["gate"] == g and e["at"] == t
        )
        require(
            adv == bool(boost)
            and len(faces) == 1 + int(adv)
            and max(floor, *faces) + mod == total,
            "unearned advantage",
        )
        if v.get("coaching"):
            require(boost <= 1, "duplicate support")


def verify(v, before):
    require(v["rankEligible"] is False and not v["problem"], "gap")
    verify_early(v)
    verify_anchor(v, before)
    check_care(v)
    gates(v)
    verify_support(v)


def field(b, v):
    # Causal checkpoint before moving the shortbow or before assigning a
    # helper. Preserve actual slots, injuries and the cost of all earlier turns.
    q = v["q"]
    if q["extra"] == "gate":
        require(
            b["start"]["actors"] == v["start"]["actors"]
            and b["start"]["at"] == v["start"]["at"]
            and b["treatment"] == v["treatment"][: len(b["treatment"])],
            "different gate start",
        )
        require(
            not b["rolls"] or b["rolls"][0][5][0] == v["rolls"][0][5][0], "changed roll"
        )
    elif q["extra"] == "arrival":
        require(
            due(v)
            and b["boundary"][:2] == v["boundary"][:2]
            and b["actions"][:8] == v["actions"][:8],
            "changed approach",
        )
    elif b["stop"] == "laboratory companions":
        require(
            b["final"] == v["branch"][0]["positions"]
            and b["at"] == v["branch"][0]["at"],
            "changed casualty",
        )
    else:
        require(
            b["branch"][0] == v["branch"][0] and v["branch"][0]["stage"] == "contact",
            "changed appointment",
        )
    for t, i, op, ch, what, _ in v["turns"]:
        if op == "stow":
            require(
                ch == "free"
                and i == "rogue"
                and what == "shortbow"
                and any(r[:4] == [t, i, "bind-wounds", "main"] for r in v["turns"]),
                "phantom extra hand",
            )
        if op == "bind-wounds" and t > v["start"]["at"]:
            require(
                any(
                    z[0] < t
                    and z[1] == what
                    and z[2] == "disrupt"
                    and z[5] == v["phases"][-1]["name"]
                    for z in v["receipts"]
                ),
                "no gate casualty",
            )
