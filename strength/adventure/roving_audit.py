"""Audit preparations, presence, payment, timing and a real follow-up crossing."""

from collections import Counter

from . import court_audit as known
from . import roving
from .chain_catalog import require
from .roving_alert import Occasion

RETURNERS = ("cleric", "warlock", "rogue", "wizard")
HP = {"Orc": 15, "Gnoll": 22, "Wight": 45}


def crossing(v):
    first = roving.first(v)
    if not first:
        return None
    t = first[0]
    guards = []
    for e in known.events(v, "patrol-post", "patrol"):
        if e["point"] == "area33" and e["at"] <= t:
            guards.extend(e["detail"])
    # These frozen openings have no earlier injury or contact in 33.
    # Do not infer occupancy from the survivors AFTER the fight.
    require(
        not any(e[0] < t and e[1].startswith("relief-") for e in v["salvos"]),
        "unsafe guard assumption",
    )
    require(
        len(v["scuffle"]) == 10
        and all(e[0] < t for e in v["scuffle"])
        and any(x[0] == "thayan35" and x[-1] for x in v["endRoom"]),
        "no prior defeat",
    )
    return Occasion("party", "g31-g33", t, "hall", "outpost", 0, 0, True, tuple(guards))


def prefix(b, v, t):
    for k in [
        "research",
        "expenses",
        "decision",
        "scuffle",
        "line",
        "foe",
        "endRoom",
        "troll",
        "terms",
        "leverage",
        "appearances",
        "responses",
        "residents",
    ]:
        require(v[k] == b[k], "changed prior " + k)
    for k in ["actors", "at", "cause"]:
        require(v["start"][k] == b["start"][k], "changed starting " + k)
    require(v["earlier"]["arrivals"] == b["earlier"]["arrivals"], "changed approach")
    for name in ["salvos", "shots", "activity", "spells", "retrieval", "rolls"]:
        require(
            [i for i in v[name] if i[0] < t] == [i for i in b[name] if i[0] < t],
            "earlier " + name,
        )
    require(
        v["phases"][0] == b["phases"][0]
        and v["receipts"][: v["receipts"].index(roving.first(v)) + 1]
        == b["receipts"][: b["receipts"].index(roving.first(b)) + 1],
        "different arrival",
    )
    if "patrol" in b:
        require(b["patrol"] == v["patrol"], "changed garrison")
    else:
        require(not known.events(v, "reinforcements", "patrol"), "early replacement")


def visitors(v, e, spec):
    check, *rest = v["boundary"]
    t = e.at
    ids = ["roaming-" + spec["type"] + "-" + str(i + 1) for i in range(spec["count"])]
    troops = (
        {"thayan33", "thayan35", "troll35"}
        | known.SQUAD
        | {g.replace("35", "33") for g in known.SQUAD}
    )
    require(
        check["kind"] == "return-check"
        and check["level"] == e.alert == v["alert"]["book"] == 0
        and check["actor"] == roving.first(v)[1] == "cleric"
        and check["at"] == t
        and check["covering"] == list(e.blocking)
        and len(check["originals"]) == 23
        and set(check["originals"]) == troops
        and set(check["fallen"]) <= troops
        and len(set(check["fallen"])) > len(troops) // 2,
        "unverified check",
    )
    active = e.rolls(spec["rule"]) == 1
    require(
        check["called"] == active and len(rest) == (len(ids) + 1 if active else 0),
        "duplicated or missing contact",
    )
    if active:
        # The apply callback records the departure point before transfer effects.
        # Require the separate paid destination below, and the final positions.
        cue, *entry = rest
        require(
            cue == dict(kind="footsteps", at=t, **{"from": "34"}, listeners=["cleric"])
            and entry
            == [
                dict(kind="patrol-enters", at=t + 6, actor=i, feet=30, point="bend34")
                for i in ids
            ],
            "no prior warning or invalid arrival",
        )
    require(
        [a["id"] for a in v["visitors"]] == ids
        and all(
            a["maxHp"] == HP[spec["type"]]
            and a["at"] == ("area33" if active else "bend34")
            and a["dead"] == (a["hp"] == 0)
            and (active or a["hp"] == a["maxHp"])
            for a in v["visitors"]
        ),
        "lost identity",
    )
    key = v["extraKey"]
    pos = key["position"]
    require(
        key["zones"] == ["Dread Legion Outpost"]
        and key["id"] == pos["id"] == "wandering-key"
        and not key["destroyed"]
        and pos["at"] == v["visitors"][0]["at"]
        and pos["holder"] == (ids[0] if v["visitors"][0]["hp"] else None),
        "missing independent key",
    )
    moves = (
        [[t + 6, i, "approach-from-bend", "movement", "area33"] for i in ids]
        if active
        else []
    )
    extra = [r for r in v["salvos"] if r[1].startswith("roaming-")]
    shots = []
    prev = {}
    n = Counter()
    for tick, g, j, hits in extra:
        n[g] += 1
        require(
            active
            and g in ids
            and j == n[g]
            and tick >= prev.get(g, t) + 6
            and 1 <= len(hits) <= (2 if spec["type"] == "Wight" else 1),
            "extra attack",
        )
        shots.append([tick, g, "2e-guard-attack", "main", hits[0][0]])
        prev[g] = tick
        for k, (target, hp, damage, after, critical) in enumerate(hits):
            require(
                any(
                    r[1] == target
                    and r[2] == "cross-black"
                    and r[5] == "g31"
                    and r[0] < tick
                    for r in v["receipts"]
                ),
                "shot through portal",
            )
            count = 1 + int(critical)
            bonus, die = {"Gnoll": (1, 8), "Orc": (3, 6), "Wight": (2, 8)}[spec["type"]]
            require(
                hp > 0
                and after == max(0, hp - damage)
                and (
                    damage == 0
                    and not critical
                    or bonus + count <= damage <= bonus + count * die
                ),
                "bad damage",
            )
            if k:
                require(
                    (hits[k - 1][0] == target) == bool(hits[k - 1][3]), "second arrow"
                )
    require(v["orders"] == moves + shots, "no movement or attack payment")
    for tick, target, raw, amount, ammo in v["arrows"]:
        require(
            target in ids
            and active
            and tick >= t + 6
            and amount == (raw // 2 if spec["type"] == "Wight" else raw)
            and any(
                z[0] == tick and z[2:4] == [target, ammo] and z[-2] == amount
                for z in v["shots"]
            ),
            "arrow or resistance",
        )
    if v["passed"]:
        require(not active or all(a["dead"] for a in v["visitors"]), "unsafe receipt")


def response(v):
    if "actions" not in v:
        return
    first = roving.first(v)[0]
    seen = set()
    for t, g, op, ch, target in v["actions"]:
        if ch in ("main", "bonus"):
            require((t, g, ch) not in seen, "double action")
            seen.add((t, g, ch))
        if op == "2e-dodge" and t == first:
            require(v["boundary"][0]["called"] and g != "wizard", "foreknowledge")
    require(
        len(v["blasts"])
        == sum(s[2] == "cast-fireball" and s[5] == "line33" for s in v["spells"]),
        "unpaid offset",
    )
    for event in v["blasts"]:
        require(
            v["q"]["aim"]
            and event["actor"] == "wizard"
            and event["range"] == 25
            and len(event["targets"]) >= 2
            and all(d == 15 and g not in RETURNERS for g, d, x in event["targets"])
            and sorted(event["friendly"]) == sorted([[i, 25] for i in RETURNERS])
            and [
                event["at"],
                "wizard",
                "cast-fireball",
                event["rank"],
                "slot",
                "line33",
            ]
            in v["spells"],
            "unsafe blast",
        )
    for i, g in enumerate(RETURNERS):
        require(
            any(
                r[:4] == [first + 6 * int(i == 3), g, "cross-black", "movement"]
                for r in v["actions"]
            ),
            "missing crossing",
        )


def verify(b, v):
    e = crossing(b)
    require(e and roving.first(v)[0] == e.at, "not a return")
    prefix(b, v, e.at)
    visitors(v, e, v["q"]["detail"])
    # The old validator caps attacks at one for unrecognized NPCs.
    # Independently account for the entire extra column above.
    known.check(
        v | dict(salvos=[s for s in v["salvos"] if not s[1].startswith("roaming-")])
    )
    response(v)
    if not v["boundary"][0]["called"] and "aim" not in v["q"]:
        require(
            all(
                v[k] == b[k]
                for k in (
                    "final",
                    "at",
                    "actors",
                    "salvos",
                    "care",
                    "proof",
                    "halted",
                    "receipts",
                    "key",
                    "rolls",
                    "spells",
                    "alert",
                    "shots",
                    "duty",
                    "shiftEnd",
                )
            ),
            "skipping a roll changed the original guards",
        )
