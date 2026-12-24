"""Check the actual actor and the ammunition, hit and spell records at each turn."""

from collections import Counter

from . import legion_stock as supplies
from . import roving
from . import roving_audit as original
from .chain_catalog import require

HP = {
    "Troll": 84,
    "Zombie": 22,
    "Skeleton": 13,
    "Thayan Warrior": 52,
    "Thayan Apprentice": 27,
    "Dread Warrior": 37,
    "Deathlock Wight": 37,
    "Commoner": 4,
    **original.HP,
}


def crossing(b, v):
    old = original.crossing(b)
    first = roving.first(v)
    require(first and not v["rankEligible"], "missing boundary")
    t = first[0]
    if not v.get("cure"):
        require(old.at == t, "different crossing")
        original.prefix(b, v, t)
    else:
        # Deliberate intervention before the portal. Preserve everything before it.
        (cast,) = v["cure"]
        require(
            v["start"]["actors"] == b["start"]["actors"]
            and v["start"]["at"] == b["start"]["at"]
            and v["phases"][0] == b["phases"][0]
            and v["scuffle"] == b["scuffle"]
            and v["research"] == b["research"],
            "changed preparation",
        )
        for field in (
            "salvos",
            "spells",
            "care",
            "rolls",
            "shots",
            "activity",
            "decision",
        ):

            def prior(row, field=field):
                return [
                    x
                    for x in row[field]
                    if (x["at"] if isinstance(x, dict) else x[0]) < v["start"]["at"]
                ]

            require(prior(b) == prior(v), "different day " + field)
        require(
            cast["point"] == "g31-rim"
            and cast["actor"] == "cleric"
            and 0 < 4 * cast["before"] <= cast["max"]
            and cast["at"] + 6 == t
            and old.at in (t - 6, t),
            "unpaid wait",
        )
        rank = len(cast["faces"]) // 2
        require(
            len(cast["faces"]) == 2 * rank
            and all(1 <= i <= 8 for i in cast["faces"])
            and [cast["at"], "cleric", "cast-cure-wounds", rank, "slot", "cleric"]
            in v["spells"]
            and cast["amount"] == sum(cast["faces"]) + cast["mod"]
            and min(cast["max"], cast["before"] + cast["amount"])
            == cast["after"]
            == cast["before"] + cast["healed"],
            "invalid self healing",
        )
    check, *events = v["boundary"]
    require(
        check["actor"] == first[1] == "cleric"
        and check["at"] == t
        and check["covering"] == list(old.blocking)
        and check["level"] == 0
        and len(set(check["fallen"])) > len(check["originals"]) // 2
        and len(check["originals"]) == 23
        and check["rolled"] == bool(old.rolls("vacant")),
        "wrong encounter",
    )
    people = v["q"]["detail"]["people"]
    require(
        check["called"] == bool(people)
        and len(events) == (len(people) + 1 if people else 0),
        "wrong warning",
    )
    if people:
        require(
            events[0]
            == {"kind": "footsteps", "at": t, "from": "34", "listeners": ["cleric"]},
            "information went through gate",
        )
    require(v["passed"] == bool(v["proof"]), "false delivery")
    if v["passed"]:
        require(
            v["proof"]["key"] == "rebel-key"
            and v["proof"]["custodian"] == v["key"]["holder"] == "follow-lead"
            and v["reusable"]
            and {
                a[1]
                for a in v["receipts"]
                if a[2] == "cross-black"
                and a[1].startswith("follow-")
                and a[0] <= v["proof"]["at"]
            }
            == {"follow-lead", "follow-partner"},
            "no receipt",
        )
    return t


def column(v, t):
    spec = v["q"]["detail"]
    people = {p["id"]: p["type"] for p in spec["people"]}
    require([p["id"] for p in v["visitors"]] == list(people), "identity mismatch")

    def arrival(i):
        return (
            "refuge33"
            if people[i] == "Commoner" and spec["formation"] == "apart"
            else "area33"
        )

    for p, n in zip(v["visitors"], v["boundary"][2:], strict=True):
        i = p["id"]
        zombie = people[i] == "Zombie"
        require(
            p["maxHp"] == HP[people[i]]
            and n["actor"] == i
            and n["speed"] == (20 if zombie else 30)
            and n["feet"] == 30
            and n["dash"] == zombie
            and n["point"] == "bend34"
            and n["to"] == arrival(i)
            and n["at"] == t + 6,
            "wrong march",
        )
        if people[i] == "Commoner":
            require(
                p["hp"] == 4 and p["at"] == arrival(i) and not p["dead"], "prisoner hit"
            )
    if not people:
        require(not v["extraKey"] and not v["orders"], "invented contact")
        return
    key = v["extraKey"]
    bearer = v["visitors"][0]
    require(
        key["zones"] == ["Dread Legion Outpost"]
        and not key["destroyed"]
        and key["position"]["at"] == bearer["at"]
        and key["position"]["holder"] == (bearer["id"] if bearer["hp"] else None),
        "missing key",
    )
    orders = []
    stock = supplies.stock(v["q"])
    capped = "stocks" in v
    if capped:
        require(stock == spec["stock"], "moved ammunition")
    left = {i: sum(x) for i, x in stock.items()}
    spent = []
    position = {i: arrival(i) for i in people}
    for i, profile in people.items():
        if profile == "Zombie":
            orders.append([t + 6, i, "rush-path", "main", None])
        orders.append([t + 6, i, "approach-from-bend", "movement", arrival(i)])
    serial = Counter()
    for now, i, n, steps in v["salvos"]:
        if not i.startswith("roaming-"):
            continue
        serial[i] += 1
        profile = people[i]
        require(
            i in people
            and profile != "Commoner"
            and n == serial[i]
            and now >= t + 6
            and (now - t) % 6 == 0,
            "wrong shooter",
        )
        approach = [now, i, "2e-guard-move", "movement", "press33"]
        if approach in v["orders"]:
            require(
                position[i] == "area33"
                and now >= t + 12
                and (profile in ("Zombie", "Troll") or capped and left[i] == 0),
                "unpaid approach",
            )
            orders.append(approach)
            position[i] = "press33"
        melee = position[i] == "press33"
        require(profile not in ("Zombie", "Troll") or melee, "attack out of reach")
        max_hits = (
            3
            if profile == "Troll"
            else 2
            if profile in ("Wight", "Deathlock Wight")
            or melee
            and profile in ("Thayan Warrior", "Dread Warrior")
            else 1
        )
        require(1 <= len(steps) <= max_hits, "extra strike")
        if i in left and not melee:
            old = left[i]
            left[i] -= len(steps)
            if capped:
                require(left[i] >= 0, "ammunition exhausted")
                spent.append(
                    {
                        "kind": "ammunition",
                        "at": now,
                        "actor": i,
                        "before": old,
                        "after": left[i],
                        "point": "area33",
                    }
                )
        for target, hp, damage, after, _ in steps:
            require(
                hp > 0
                and after == max(0, hp - damage)
                and any(
                    r[0] < now
                    and r[1] == target
                    and r[2] == "cross-black"
                    and r[5] == "g31"
                    for r in v["receipts"]
                ),
                "shot across gate",
            )
        orders.append([now, i, "2e-guard-attack", "main", steps[0][0]])
    require(
        orders == v["orders"]
        and spent == v.get("stocks", [])
        and all(position[s["id"]] == s["at"] for s in v["visitors"]),
        "movement or debit",
    )
    main = [(a, i) for a, i, _, channel, _ in orders if channel == "main"]
    require(len(main) == len(set(main)), "second main action")
    for h in v["patrolHits"]:
        role = people[h["id"]]
        check = (
            role in ("Zombie", "Dread Warrior")
            and h["before"]["hp"] > 0
            and h["amount"] >= h["before"]["hp"]
            and h["type"] != "radiant"
            and not h.get("critical")
        )
        require(
            check == ("fortitude" in h) and role != "Commoner", "incorrect fortitude"
        )
        if check:
            d = h["fortitude"]
            require(
                d["stat"] == "con"
                and d["dc"] == 5 + h["amount"]
                and d["modifier"] == 3
                and d["passed"]
                == (d["faces"][0] + 3 >= d["dc"])
                == bool(h.get("stand"))
                == bool(h["after"]["hp"] == 1),
                "ignored fortitude",
            )
    links = [p for p in v["pending"] if p["kind"] == "var-notice"]
    require(len(links) == v["alert"]["book"] and len(links) <= 1, "alert")
    if links:
        require(
            people[links[0]["id"]] == "Dread Warrior"
            and links[0]["at"] == v["at"] == links[0]["first"] + 18 == t + 24
            and not v["passed"]
            and bearer["hp"] > 0
            and all(row[0] < v["at"] for row in v["orders"]),
            "free extra turn",
        )


def magic(v, t):
    for (who, _hp, initial), (actor, _, last) in zip(
        v["start"]["actors"], v["actors"], strict=True
    ):
        used = [
            (r[0], r[3])
            for r in v["spells"]
            if r[0] >= v["start"]["at"] and r[1] == who and r[4] == "slot"
        ]
        require(
            actor == who
            and len({x for x, _ in used}) == len(used)
            and all(
                a - b == sum(rank == i for _, rank in used)
                for i, (a, b) in enumerate(zip(initial, last, strict=True), 1)
            ),
            "wrong slot or time",
        )
    spec = v["q"]["detail"]
    style = spec.get("tactic", "fixed")
    for blast in v["blasts"]:
        require(
            not (spec["kind"] == "escort" and spec["formation"] == "standard")
            and all("Commoner" not in i and d <= 20 for i, d, _ in blast["targets"]),
            "friendly fire",
        )
        if blast["rank"] == 5:
            require(style != "fixed" and len(blast["targets"]) >= 3, "unearned fifth")
    events = v.get("field", [])
    casts = [r for r in v["spells"] if r[2] == "cast-spirit-guardians"]
    require(not any(x[1] for x in v.get("remaining", [])), "unresolved focus")
    aura = None
    seen = set()
    for e in events:
        when = e["at"]
        require(when >= t + 6 and style in ("ending", "onset"), "early ward")
        if e["kind"] == "spirits-begin":
            require(
                aura is None
                and len(e["targets"]) >= 3
                and set(e["friends"])
                == set(original.RETURNERS)
                | {p["id"] for p in spec["people"] if p["type"] == "Commoner"}
                and e["ends"] == when + 600,
                "wrong exclusions",
            )
            require(
                casts.pop(0)
                == [
                    when,
                    "cleric",
                    "cast-spirit-guardians",
                    e["rank"],
                    "slot",
                    "cleric",
                ],
                "free spell",
            )
            active = True
            aura = e
            initial = 0
            continue
        require(aura is not None and when < aura["ends"], "unpaid pulse")
        if e["kind"] == "spirits-end":
            require(
                initial == int(style == "onset") and active == (e["cause"] == "clear"),
                "end mismatch",
            )
            aura = None
            continue
        require(active, "lost concentration")
        if e["kind"] == "spirits-check":
            (d,) = e["faces"]
            active = e["hp"] > 0 and d["face"] + d["mod"] >= d["dc"]
            require(
                d["dc"] == min(30, max(10, e["amount"] // 2))
                and active == e["active"]
                and any(
                    tx == when
                    and g == e["striker"]
                    and any(
                        hit[0] == "cleric"
                        and hit[2] == e["amount"]
                        and hit[3] == e["hp"]
                        for hit in steps
                    )
                    for tx, g, _, steps in v["salvos"]
                ),
                "wrong damage or save",
            )
            continue
        require(
            e["kind"] == "spirits-hit"
            and e["point"] == "g33-rim"
            and e["rank"] == aura["rank"]
            and e["rank"] <= e["raw"] <= 8 * e["rank"],
            "incorrect damage",
        )
        if e["when"] == "cast":
            initial += 1
            require(
                when == aura["at"] and [i for i, d in e["ranges"]] == aura["targets"],
                "wrong onset",
            )
        else:
            require(
                e["when"] == "end" and when > aura["at"] and len(e["ranges"]) == 1,
                "wrong turn",
            )
        for (i, d), check, h in zip(e["ranges"], e["throws"], e["hits"], strict=True):
            require(
                (when, i) not in seen
                and i not in aura["friends"]
                and d <= 15
                and check["id"] == i
                and check["stat"] == "wis"
                and check["passed"]
                == (check["faces"][0] + check["modifier"] >= check["dc"])
                and h == e["raw"] // (2 if check["passed"] else 1),
                "duplicate or improper damage",
            )
            seen.add((when, i))
    require(aura is None and not casts, "missing ward")


def check(b, v):
    t = crossing(b, v)
    column(v, t)
    magic(v, t)
    original.known.check(
        v | {"salvos": [s for s in v["salvos"] if not s[1].startswith("roaming-")]}
    )
    original.response(v)
