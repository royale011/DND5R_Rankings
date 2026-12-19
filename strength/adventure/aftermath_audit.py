"""Independent checks of intervention, identity, spell payment, grid and outcome evidence."""

from collections import Counter
from itertools import pairwise

from .field_profiles import require
from .grid_policy import consistent

NAMES = ("wizard", "cleric", "warlock", "rogue")
NATIVE = {"2A": 5, "4D": 17, "4A": 19}
limits = {5: 32, 17: 104, 19: 116}


def fees(day, r):
    if day == "2A":
        for t, i, payments in r["paid"]:
            for who, name, rank in payments:
                yield who, name, rank, (t, i)
    elif day == "4A":
        for _, turn, active, id0, name, rank, _ in r["paid"]:
            yield id0, name, rank, (turn, active)
    else:
        spells = {}
        for uid, id0, t, rank, spell in r["paid"]:
            require(uid not in spells, "duplicate payment")
            spells[uid] = id0, t, rank, spell
        for turn, id0, uid, action, target, rank in r["orders"]:
            if not rank:
                continue
            name = {
                "dispel-pillar": "Dispel Magic",
                "help-main": "Heal",
                "help-mass": "Mass Heal",
                "help-bonus": "Healing Word",
            }[action]
            if any(x[:3] == [uid, name, "countered"] for x in r["reactions"]):
                require(uid not in spells, "charged interrupted cast")
                continue
            require(
                spells.pop(uid, None) == (id0, 6 * turn, rank, name), "unpaid action"
            )
            yield id0, name, rank, (turn, id0)
        require(all(v[0] == "Trobriand" for v in spells.values()), "unowned payment")


def roster(q, r):
    day = q["day"]
    a, b = r["begin"]["team"], r["end"]
    keys = tuple(k.title() for k in NAMES) if day == "4A" else NAMES
    require(
        len(r["begin"]["prepared"]) == 4 and len(r["tape"]) == 64 and r["now"] >= 0,
        "missing observations",
    )
    for team in (a, b):
        require(tuple(t[0] for t in team) == keys, "different original party")
        for j, person in enumerate(team):
            id0, cls, hp, dead, stable, loss, success, _budget = person
            require(
                cls == ("Ref" if q["control"] and j == 1 else id0.title()),
                "seat substitution failed",
            )
            require(
                hp >= 0
                and not (hp > 0 and (dead or stable))
                and not (dead and stable)
                and min(loss, success) >= 0,
                "invalid vital state",
            )
    if q["control"]:
        require(
            a[1][2] == limits[NATIVE[day]]
            and not r["begin"]["prepared"][1]
            and not a[1][7],
            "foreign benefit on Ref",
        )
    remaining = {p[0]: p[7].copy() for p in a}
    seen = set()
    charged = Counter()
    for actor, name, rank, turn in fees(day, r):
        require(actor in remaining and type(rank) is int and rank >= 0, "unknown spend")
        if not rank:
            continue
        at = actor, turn
        require(at not in seen, "paid twice on one turn")
        seen.add(at)
        pool = remaining[actor]
        require(rank <= len(pool) and pool[rank - 1] > 0, "slot debt")
        pool[rank - 1] -= 1
        charged[actor, name, rank] += 1
    require(all(remaining[t[0]] == t[7] for t in b), "slot mismatch")
    return charged


def segment(rule, left, right, prior, slow):
    dx, dy = [abs(l - r) for l, r in zip(left, right, strict=True)]
    consistent(max(dx, dy) == 5 and min(dx, dy) in (0, 5), "nonadjacent")
    diagonal = dx == dy and rule == "alternating"
    return (10 if diagonal and prior else 5) * (1 + int(slow)), prior ^ int(diagonal)


def span(rule, vector):
    d = sorted(map(abs, vector), reverse=True)
    consistent(len(d) == 3 and all(x % 5 == 0 for x in d), "broken footprint")
    return d[0] + (5 * (d[1] // 10) if rule == "alternating" else 0)


def geometry(day, rule, geo):
    require(rule in ("square", "alternating") and geo["ranges"], "no geometry")
    count = 0
    for x, y, z, actual, hits in geo["ranges"]:
        require(type(hits) is int and hits > 0, "invalid audit weight")
        consistent(span(rule, [x, y, z]) == actual, "incorrect range")
        count += hits
    cursor = {}
    steps = 0
    for move in geo["moves"]:
        if day == "2A":
            (
                t,
                idx,
                who,
                start,
                end,
                old,
                new,
                total,
                budget,
                path,
                costs,
                slows,
                _other,
            ) = move
            key = (t, idx, who)
            consistent(
                path and path[-1] == end and len(path) == len(costs) == len(slows),
                "partial path",
            )
        else:
            t, who, start, end, old, new, total, budget = move
            key = t, who
            path, costs, slows = [end], [total], [0]
        carry = cursor.get(key, 0)
        consistent(
            old == carry and 0 < total <= budget and total == sum(costs),
            "reset diagonal or free movement",
        )
        for (x, y), cost, slow in zip(
            pairwise([start, *path]), costs, slows, strict=True
        ):
            require(slow in (0, 1), "unknown terrain")
            actual, carry = segment(rule, x, y, carry, slow)
            consistent(actual == cost, "wrong step cost")
            steps += 1
        consistent(carry == new, "wrong next diagonal")
        cursor[key] = carry
    return count, steps


def town(q, r, paid):
    require(
        len(r["arriving"]) == 8
        and {p[0] for p in r["arriving"]} == {f"civil-{i}" for i in range(1, 9)},
        "civilian substituted",
    )
    require(
        [v[0] for v in r["loc"]] == list(NAMES)
        and r["now"] <= (480 if "prior" in r else q["until"]),
        "different stop",
    )
    for who, x, y, zone in r["loc"]:
        consistent((y + 2.5 <= -240) == (zone == "south-safe"), "different line")
    counts = Counter()
    for event in r["events"]:
        code = event["action"]
        if code in (
            "aid-check",
            "aid-lift",
            "Healing Word",
            "Spare the Dying",
            "Cure Wounds",
        ):
            who = event.get("actorId", event.get("id"))
            require(
                who in NAMES
                and 0 <= event["at"] <= r["now"]
                and event["target"] != who,
                "self or foreign help",
            )
            distance = event["distance"]
            delta = [a - b for a, b in zip(event["from"], event["to"], strict=True)]
            consistent(
                span(q["mode"], [*delta, 0])
                == distance
                <= {"Healing Word": 60, "Spare the Dying": 30}.get(code, 5),
                "out of reach",
            )
            if code == "aid-check":
                medic(event)
            if code == "aid-lift":
                require(
                    event["hands"] >= 2
                    and event["body"] <= event["weight"] <= 2 * event["capacity"]
                    and event["drag"] == (event["weight"] > event["capacity"]),
                    "impossible lift",
                )
            if code in ("Healing Word", "Cure Wounds"):
                require(
                    event["before"]["hp"] == 0
                    and event["restored"] == event["after"]["hp"] > 0
                    and event["rolled"] >= event["restored"],
                    "unsupported treatment",
                )
                counts[who, code, event["rank"]] += 1
        if code == "cover-assessed":
            n = event["blocked"]
            require(
                0 <= n <= 4
                and event["bonus"] == (5 if n >= 3 else 2 if n else 0)
                and event["applied"] == max(event["bonus"], event["applied"])
                and event["applied"] in (0, 2, 5),
                "spurious cover",
            )
        if code == "escape-step":
            consistent(
                event["cost"] <= event["left"]
                and max(
                    abs(x - y)
                    for x, y in zip(event["before"], event["to"], strict=True)
                )
                == 5,
                "unearned sidestep",
            )
    require(
        counts
        == Counter(
            {k: n for k, n in paid.items() if k[1] in ("Cure Wounds", "Healing Word")}
        ),
        "incorrectly attributed heal",
    )


def medic(e):
    require(
        1 <= e["die"] <= 20 and (e["die"] + e["mod"] >= 10) == e["success"],
        "inconsistent Medicine",
    )


def chamber(q, r, paid):
    views = r["views"]
    require(
        1 <= len(views) <= 4
        and r["round"] <= 24
        and r["frames"]
        and len(r["frames"]) == r["round"] * 7,
        "bad initiative extent",
    )
    for n, v in enumerate(views, 1):
        require(
            v["round"] <= 6 * n and (not v["paused"] or v["round"] == 6 * n),
            "lost checkpoint",
        )
        frame = r["frames"][v["round"] * 7 - 1]
        require(
            frame[:2] == [v["now"], v["round"]]
            and frame[3] == [a[2:7] for a in v["team"]]
            and frame[5] == v["dragon"]["hp"]
            and frame[4] == (v["dragon"]["bonds"] == "unbound")
            and (not any(frame[6])) == v["chamber"],
            "jump across checkpoint",
        )
    require(
        views[-1]["team"] == r["end"] and views[-1]["paused"] == r["paused"],
        "missing closing team",
    )
    events = r["events"]
    gifts = [e for e in events if e["kind"] in ("crystal-gift", "crystal-handoff")]
    require(
        views[-1]["delivered"]
        == bool(gifts and gifts[-1]["kind"] == "crystal-handoff")
        == all(x["holder"] == "Rogue" for x in r["custody"]),
        "missing handoff",
    )
    if gifts:
        require(
            gifts[0]["kind"] == "crystal-gift"
            and len(gifts) <= 2
            and len(r["custody"]) == 4
            and views[-1]["chamber"]
            and views[-1]["dragon"]["bonds"] == "unbound",
            "invalid gift",
        )
    for e in events:
        k = e["kind"]
        if k in ("after-check", "after-heal"):
            consistent(
                e["feet"] <= (5 if k == "after-check" else 60), "unreachable treatment"
            )
            if k == "after-check":
                medic(e)
            if k == "after-heal" and e["after"]:
                require(
                    any(
                        p[:5]
                        == [e["at"], e["round"], e["owner"], e["id"], "Healing Word"]
                        for p in r["paid"]
                    ),
                    "unpaid recovery",
                )
        if k == "mortality":
            require(
                e["hp"] in (0, 1) and not (e["hp"] and (e["dead"] or e["stable"])),
                "invalid death save",
            )
    turns = []
    for j, e in enumerate(r["frames"]):
        t, round0, who, crew, _free, hp, _enemies = e
        require(
            round0 == 1 + j // 7
            and (not j or t >= r["frames"][j - 1][0])
            and len(crew) == 4
            and 0 <= hp <= 222,
            "clock or actor",
        )
        if j < 7:
            turns.append(who)
        require(who == turns[j % 7], "lost initiative")
    require(len(set(turns)) == 7, "duplicate turn")


def workshop(q, r, paid):
    o = r["objective"]
    roster = {name: j for j, name in enumerate(NAMES)}
    require(
        r["withdrawal"]["deadline"] == 30
        and o["at"] <= 30
        and r["now"] <= 60
        and (r["now"] < 30 or o["at"] == 30),
        "moved deadline",
    )
    prior = {x["id"] for x in r["withdrawal"]["arrivals"]}
    require(
        all(0 <= a["at"] < 30 for a in r["withdrawal"]["arrivals"])
        and prior == {n for n, i in roster.items() if o["rooms"][i] == "retreat-safe"}
        and r["withdrawal"]["all"] == (len(prior) == 4),
        "late move backdated",
    )
    selected = {
        uid: (t, id0, k, target, rank) for t, id0, uid, k, target, rank in r["orders"]
    }
    require(len(selected) == len(r["orders"]), "duplicate order")
    seen = set()
    loads = {}
    held = {}
    pos = {
        k: ("11c" if k == "rogue" or k == "cleric" and q["layout"] == "apart" else "13")
        for k in NAMES
    }
    advance = {
        "11c": "passage-11c",
        "13": "passage-13",
        "passage-13": "retreat-safe",
        "passage-11c": "retreat-safe",
    }
    progress = Counter()
    for e in r["events"]:
        k = e["type"]
        who = e.get("id")
        if k == "set-down":
            require(held.pop(who, None) == e["patient"], "unknown patient")
        if k in ("aid-heal", "aid-lift", "aid-check"):
            uid = e["action"]
            target = e["target"]
            require(
                uid in selected
                and uid not in seen
                and selected[uid][:2] == (e["round"], who)
                and selected[uid][3] == target
                and target != who,
                "unpaid treatment",
            )
            require(
                pos[who] == e["room"] == pos[target]
                and abs(progress[who] - progress[target]) <= 5,
                "treatment across a wall",
            )
            seen.add(uid)
            if k == "aid-check":
                medic(e)
            elif k == "aid-heal":
                name = e["spell"]
                rank = e["rank"]
                portions = e["portions"]
                ids = [p[0] for p in portions]
                require(
                    ids
                    and len(set(ids)) == len(ids)
                    and target in ids
                    and all(
                        pos[x] == room == pos[who]
                        and 0 <= hp <= now <= maximum
                        and gained == now - hp
                        and gained <= e["amount"]
                        for x, hp, gained, now, maximum, room in portions
                    ),
                    "unreachable or invented healing",
                )
                require(
                    next(p[2] for p in portions if p[0] == target) == e["restored"],
                    "target differs from patient",
                )
                if name == "Mass Heal":
                    require(
                        q["plan"] == "mass"
                        and rank == 9
                        and e["allies"] == ids
                        and who in ids
                        and sum(p[2] for p in portions) <= 700,
                        "invalid healing pool",
                    )
                else:
                    require(ids == [target], "single target spell spread")
                expected = (
                    700 // len(ids)
                    if name == "Mass Heal"
                    else (
                        sum(e["rolls"]) + 5
                        if name == "Healing Word"
                        else 70 + 10 * (rank - 6)
                    )
                )
                require(
                    (who, name, rank) in paid
                    and e["amount"] == expected >= e["restored"] > 0
                    and len(e["rolls"]) == (2 * rank if name == "Healing Word" else 0),
                    "bad healing",
                )
            else:
                require(
                    e["weight"] <= 2 * e["capacity"]
                    and e["drag"] == (e["weight"] > e["capacity"])
                    and target not in held.values(),
                    "bad load",
                )
                held[who] = target
                loads[who] = e["drag"]
        if k == "aid-route":
            amount = e["spent"]
            require(
                pos[who] == e["room"]
                and progress[who] == e["old"]
                and 0 < amount <= e["available"]
                and e["feet"] == 20
                and e["old"] + amount <= 20
                and e["reached"] == (e["old"] + amount == 20),
                "broken route",
            )
            t = e.get("target")
            require(
                held.get(who) == t
                and (
                    not t
                    or (pos[t] == pos[who] and (not loads[who] or e["available"] <= 10))
                ),
                "impossible passenger",
            )
            for id0 in ([who, t] if t else [who]):
                if e["reached"]:
                    pos[id0] = advance[pos[id0]]
                    progress[id0] = 0
                else:
                    progress[id0] += amount
    require(pos == r["loc"], "unverified movement")


def check(q, r):
    charges = roster(q, r)
    if q["day"] == "4D":
        workshop(q, r, charges)
    if q["day"] == "4A":
        chamber(q, r, charges)
    if q["day"] == "2A":
        town(q, r, charges)
