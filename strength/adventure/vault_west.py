"""A patrol's location, turn, and use of a warrior as a conduit are distinct facts."""

from collections import Counter

from . import grid_audit, grid_policy, horizon_check, vault_rise
from .chain_catalog import require


def geometry(mode, k, row):
    horizon_check.geometry(mode, k, row)
    for x in row.get("approachMoves", []):
        feet = grid_audit.span(grid_audit.diff(x["from"], x["to"]), mode)
        grid_policy.consistent(
            feet == x["feet"] and feet <= x["speed"], "illegal charge"
        )
    for x in row["aims"]:
        if x["aim"] == "open-west":
            grid_policy.consistent(
                x["center"] == [-25, 0, 0]
                and all(y[3] > 20 for y in x["team"])
                and all(y[3] <= 20 for y in x["targets"]),
                "unsafe offset",
            )
    for e in row.get("darts", []):
        for who in e["seen"]:
            grid_policy.consistent(
                who["distance"]
                == grid_audit.span(grid_audit.diff(who["source"], who["point"]), mode)
                <= 120,
                "missile distance",
            )
    for event in row.get("west", []):
        for role in event.get("threats", []):
            for x in role["seen"]:
                grid_policy.consistent(
                    x["distance"]
                    == grid_audit.span(grid_audit.diff(x["from"], x["to"]), mode)
                    <= 60,
                    "counterspell distance",
                )


def west(v, parent):
    q = v["q"]
    require(q["picket"] == vault_rise.picket(q), "wrong encounter draw")
    if not v["west"]:
        require(
            parent["stop"] != "alert"
            and v["turns"] == parent["turns"]
            and v["final"] == parent["final"]
            and not v["dutyTime"],
            "premature entry",
        )
        return
    require(
        parent["stop"] == "alert"
        and parent["at"] == 14412
        and v["branch"][:1] == parent["branch"][:1],
        "not a pending check",
    )
    cue = v["west"][0]
    west = next(x for x in v["branch"] if x["stage"] == "west")
    require(
        cue["at"] == west["at"] == 14412
        and cue["book"] == 1
        and cue["kind"] == "west-warning"
        and cue["listeners"]
        == (["wizard", "warlock", "rogue"] if q["hears"] else ["wizard"]),
        "free information",
    )
    for actor in ("warlock", "rogue"):
        first = next(x for x in v["turns"] if x[0] >= 14412 and x[1] == actor)
        require(
            first[0] == (14412 if q["hears"] else 14418)
            and first[2:5] == ["walk", "movement", "area32"],
            "unpaid response",
        )
    if q["watchRest"]:
        receipts = v["dutyTime"]
        require(
            len(receipts) == 3
            and {
                r["actorId"]
                for r in receipts
                if r["at"] == 3750 and r["completed"] and r["kind"] == "short-rest"
            }
            == {"wizard", "warlock", "rogue"}
            and v["alert"]["project"] == 2
            and west["actors"][0][2][4] == 1,
            "rest for free",
        )
    else:
        require(
            not v["dutyTime"]
            and parent["final"] == west["positions"]
            and parent["actors"] == west["actors"]
            and parent["key"] == west["key"],
            "different watch",
        )
    guests = {x["id"]: x for x in v["visitorsWest"]}
    entries = [e for e in v["west"] if e["kind"] == "west-arrival"]
    require(
        len(guests) == len(entries) == 5
        and {
            e["actor"]
            for e in entries
            if e["at"] == 14418 and e["feet"] == 30 and e["to"] == "west-of-court"
        }
        == set(guests)
        and [x["maxHp"] for x in guests.values()] == [45, 37, 37, 37, 37],
        "bad approach",
    )
    attacks = Counter()
    stock = {i: sum(t) for i, t in q["picket"]["stock"].items()}
    for t, who, seq, steps in v["salvos"]:
        if who not in guests:
            continue
        require(14418 <= t and who in stock and t % 6 == 0, "before arrival")
        attacks[t, who] += 1
        if stock[who] > 0:
            stock[who] -= len(steps)
            require(stock[who] >= 0, "unpaid arrow")
    require(max(attacks.values(), default=0) <= 1, "extra action")
    for h in v["hitsWest"]:
        require(h["at"] >= 14418 and h["id"] in guests, "blind shot")
        should = (
            h["id"] != "west-0"
            and h["before"]["hp"] > 0
            and h["amount"] >= h["before"]["hp"]
            and not h.get("critical")
            and h["type"] != "radiant"
        )
        require(should == bool(h.get("fortitude")), "missing Undead Fortitude")
        if should:
            test = h["fortitude"]
            require(
                test["dc"] == 5 + h["amount"]
                and test["modifier"] == 3
                and (test["faces"][0] + 3 >= test["dc"])
                == test["passed"]
                == (h["after"]["hp"] == 1),
                "bad survival",
            )
    require(
        v["trailKey"]["position"]["at"] == guests["west-0"]["at"]
        and v["trailKey"]["position"]["holder"]
        == ("west-0" if guests["west-0"]["hp"] else None),
        "lost key",
    )
    link = [e for e in v["west"] if e["kind"] == "west-link"]
    if link:
        (observed,) = link
        require(
            observed["at"] == 14436 == v["at"]
            and observed["first"] == 14418
            and v["stop"] == "var"
            and observed["live"]
            == [i for i, r in guests.items() if i != "west-0" and r["hp"]]
            and observed["live"]
            and not v["passed"]
            and observed["book"] == v["alert"]["book"] == 2
            and all(t < 14436 for t, who in attacks),
            "late fourth turn",
        )
    else:
        require(v["stop"] != "var", "false link")
    if "learned" in v:
        require(
            {z["actor"] for z in v["learned"] if z["at"] == 6}
            == {"wizard", "cleric", "warlock", "rogue"},
            "no briefing",
        )
    for e in v.get("darts", []):
        targets = [x["id"] for x in e["seen"]]
        require(
            len(targets) == len(set(targets)) == e["rank"] + 2
            and sum(1 for p in e["seen"] if p["bloody"] and p["threat"]) >= 2
            and targets == [x["id"] for x in e["hits"] if 2 <= x["amount"] <= 5]
            and any(
                t == e["at"] and name == "cast-dart-spread" and r == e["rank"]
                for t, _, name, r, *_ in v["spells"]
            ),
            "invented missiles",
        )
    for e in v["treatment"]:
        if e["kind"] == "attended":
            require(
                [e["at"], e["actor"], "bind-wounds", "main", e["target"], None]
                in v["turns"],
                "missing medical action",
            )
            if e["prior"] == "dying":
                require(
                    (e["roll"] + e["mod"] >= 10) == (e["status"] == "stable"),
                    "unpaid stabilization",
                )
        if e["kind"] == "kept-watch" and e["book"] != e["oldLevel"]:
            require(e["at"] == cue["at"], "ignored trigger")
    if v["passed"]:
        require(
            v["alert"]["book"] == 1
            and not any(h["hp"] for h in guests.values())
            and v["boundary"][0]["level"] == 1
            and v["q"]["detail"]["kind"] == "Wight"
            and sum(e["kind"] == "reading-complete" for e in v["research"]) == 2,
            "unpaid handoff",
        )


def advance(v, ref):
    q = v["q"]

    def first(x):
        return [s for s in x["spells"] if s[0] <= 14418]

    require(
        first(v) == first(ref)
        and [s for s in v["salvos"] if s[0] <= 14418]
        == [s for s in ref["salvos"] if s[0] <= 14418],
        "anticipation",
    )
    actions = [tuple(x) for x in v["advanceBudget"]]
    require(
        len({(t, i, ch) for t, i, op, ch in actions if ch in ("main", "movement")})
        == len(actions),
        "unpaid additional turn",
    )
    attempts = [z for z in v["aims"] if z["aim"] == "open-west"]
    require(
        not attempts
        or (
            q["offset"]
            and q["chosen"] == "press"
            and all(a["rank"] == 5 for a in attempts)
        ),
        "unearned burst",
    )
    movers = v["approachMoves"]
    require(
        len(movers) <= 3 and len({tuple(x["to"]) for x in movers}) == len(movers),
        "occupied cell",
    )
    for entry in movers:
        require(
            entry["struckAt"] == 14418
            and entry["at"] == 14424
            and entry["from"] == [-30, 0, 0]
            and entry["to"] in ([-5, 0, 0], [-5, -5, 0], [-5, 5, 0])
            and (14424, entry["actor"], "2e-guard-move", "movement") in actions,
            "teleport to melee",
        )
    for t, i, seq, steps in v["salvos"]:
        if i.startswith("west-") and i != "west-0" and len(steps) > 1:
            require(
                any(x["actor"] == i and x["at"] <= t for x in movers)
                and len(steps) == 2,
                "double throw",
            )
