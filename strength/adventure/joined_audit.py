"""Reconstruct the two-room trip from observed events. No access to the NPC controller."""

from collections import Counter
from copy import deepcopy

from . import aftermath_audit as combat
from . import corridor_audit as floor
from . import draw_report as archive
from . import grid_policy as grid
from . import hall_recheck as bounds
from . import rescue_audit
from .corridor_audit import GUARDS, LICH, S, cells, distance, point
from .field_profiles import require
from .frontier_crown_report import DRAGON as D
from .frontier_crown_report import ITEMS, PARTY, SOURCE
from .joined_prep import ORDERS


def legal(p):
    return all(y >= -12 and floor.open_cell(p["zone"], x, y) for x, y in cells(p))


def check_body(p, places, retired, who, through):
    blocked = set()
    for t, other in places.items():
        if t == who or t in retired or t in through or other["zone"] != p["zone"]:
            continue
        blocked.update(cells(other))
    grid.consistent(
        legal(p) and cells(p).isdisjoint(blocked), "occupied or unmapped square"
    )


def step(mode, who, places, retired, dead, dest, prior, left, after, passable):
    origin = places[who]
    grid.consistent(
        origin["zone"] == dest["zone"] and origin["w"] == dest["w"], "wrong footprint"
    )
    for p in (dest, {**origin, "x": dest["x"]}, {**origin, "y": dest["y"]}):
        check_body(p, places, retired, who, passable)
    slow = int(any(places[t] == dest for t in dead if t in passable))
    price, carry = combat.segment(mode, point(origin), point(dest), prior, slow)
    grid.consistent(left - price == after >= 0, "movement overdraft")
    places[who] = dest
    return carry


def later(q, r, at, places, dead, retired, stable, recipient, carrier):
    v = r["later"]
    last = r["views"][-1]
    require(
        bool(v)
        == (
            not r["gap"]
            and last["cleared"]
            and not r["delivered"]
            and r["dragon"]["alive"]
            and r["dragon"]["bonds"] == "unbound"
            and all(places[n]["zone"] == "F2" for n in PARTY)
            and all(t[2] or t[3] or t[4] for t in r["end"])
        ),
        "selective wait",
    )
    if v is None:
        return
    require(
        v["start"] == at
        and v["end"] <= v["limit"] == at + 14460
        and v["condition"] == "clear"
        and v["crossing"]
        and v["policy"] == "relief"
        and v["places"] == r["loc"][:4]
        and v["current"] == [carrier] * 4,
        "unsupported watch",
    )
    if places[D]["w"] == 3:
        p = places[D]
        places[D] = {**p, "x": p["x"] + 1, "y": p["y"] + 1, "w": 1}
    team = {t[0]: t for t in deepcopy(v["initial"])}
    require(
        list(team) == list(PARTY)
        and all(team[t[0]][1:4] == t[2:5] and team[t[0]][5] == t[7] for t in r["end"]),
        "invented aid",
    )
    words = archive.verify_words(q, "separate", v["words"])
    due = {}
    prone = set()
    actions = []
    selected = None
    received = False
    for e in v["journal"]:
        t, name, kind = e["at"], e["id"], e["kind"]
        require(
            not received and at <= t <= v["end"] and name in PARTY,
            "backdated continuation",
        )
        at = t
        if kind == "stable":
            k = ("encounter", 0, "quiet", PARTY.index(name) + 1, "recovery", name, 0)
            (word,) = words.pop(k)
            require(
                name in stable
                and e["since"] == stable[name]
                and e["hours"] == 1 + word * 4 // 2**32
                and e["due"] == e["since"] + e["hours"] * 3600
                and team[name][1:4] == [0, False, True],
                "invented wakeup",
            )
            due[name] = e["due"]
            prone.add(name)
        elif kind == "wake":
            require(due.pop(name) == at and e["hp"] == 1, "wrong recovery")
            team[name][1:4] = [1, False, False]
        elif kind == "appointed":
            active = [t for t in PARTY if team[t][1] > 0 and t != carrier]
            require(
                selected is None
                and active
                and name == ("Rogue" if "Rogue" in active else active[0])
                and e["source"] == carrier
                and (carrier == D or team[carrier][1] > 0),
                "delegation after receipt",
            )
            selected = name
        else:
            require(
                kind in ("walk", "receive")
                and selected == name
                and e["target"] == carrier
                and at >= (actions[-1][1] if actions else v["start"]) + 6,
                "free continuation",
            )
            actions.append([at - 6, at, kind, name, carrier])
            if kind == "walk":
                require(
                    e["start"] == places[name]
                    and e["owner"] == name
                    and e["seats"]
                    == [[t, places[t], t in dead] for t in PARTY if t != name],
                    "wrong resting place",
                )
                left = 15 if name in prone else 30
                grid.consistent(
                    e["stand"] == 30 - left and e["left"] == left and e["debt"] == 0,
                    "free stand",
                )
                prone.discard(name)
                carry = 0
                for _, actor, a, b, prior, after, paid, budget in e["steps"]:
                    grid.consistent(
                        name == actor
                        and left == budget
                        and prior == carry
                        and tuple(a) == point(places[name]),
                        "broken movement",
                    )
                    to = dict(places[name], x=b[0] // 5, y=b[1] // 5)
                    carry = step(
                        q["mode"],
                        name,
                        places,
                        retired,
                        dead,
                        to,
                        carry,
                        left,
                        left - paid,
                        PARTY,
                    )
                    grid.consistent(
                        carry == after and point(to) == tuple(b), "diagonal reset"
                    )
                    left -= paid
                check_body(places[name], places, retired, name, ())
                grid.consistent(
                    e["to"] == places[name]
                    and e["after"] == left
                    and e["feet"] == distance(q["mode"], places[name], places[carrier]),
                    "wrong stop",
                )
            else:
                require(
                    e["items"] == ITEMS
                    and e["contact"] == [places[carrier], places[name]],
                    "missing crystals",
                )
                grid.consistent(
                    distance(q["mode"], *e["contact"]) == e["feet"] == 5,
                    "remote receipt",
                )
                carrier = name
                received = True
    require(
        not words
        and all(x > v["end"] for x in due.values())
        and v["end"] == at
        and v["team"] == list(team.values())
        and v["custody"] == [carrier] * 4
        and v["recipient"] == selected
        and v["final"] == [[n, places[n]] for n in PARTY]
        and (v["outcome"] == "received") == received
        and actions == [e[:5] for e in v["checks"]]
        and len(actions) == len({e[5] for e in v["checks"]}),
        "unsettled watch",
    )


def prelude(q, r):
    if q["variant"] not in ORDERS:
        require("prelude" not in r, "unexpected benefits")
        return 0
    v = r["prelude"]
    require(
        v["entry"] == 18
        and not v["recovery"]
        and not v["stress"]
        and v["element"] == "none"
        and [(x["actorId"], x["at"], x["kind"]) for x in v["turns"]]
        == [("Wizard", 0, "exploration"), ("Cleric", 12, "exploration")],
        "invalid pre-contact clock",
    )
    armor, rank, ward = ORDERS[q["variant"]]
    if q["control"]:
        rank, ward = 0, False
    slots = {k: list(z) for k, z in v["opening"]}
    prep = r["begin"]["prepared"]
    base = [
        [n, hp, ac]
        for n, hp, ac in zip(
            PARTY,
            (154, 116 if q["control"] else 193, 193, 155),
            (13, 16 if q["control"] else 18, 14, 17),
            strict=True,
        )
    ]
    require(v["initial"] == base and len(slots) == 4, "different starting party")
    if armor:
        require(
            "Mage Armor" in prep[0]
            and v["armor"] == ["a1", 6, 16, 3]
            and slots["Wizard"][0] == 4,
            "free armor",
        )
        slots["Wizard"][0] -= 1
    else:
        require("armor" not in v, "hidden armor")
    charged = []
    if rank:
        area = v["aid"]
        increase = 5 * (rank - 1)
        require(
            "Aid" in prep[1]
            and area["extra"] == increase
            and area["at"] == 12
            and area["expires"] == 28812,
            "invalid Aid",
        )
        expected = []
        raw = dict(r["initial"])
        for t, hp, _ in base[1:]:
            feet = distance(q["mode"], raw["Cleric"], raw[t])
            grid.consistent(feet <= 30, "remote Aid")
            expected.append([t, feet, hp, hp, hp + increase, hp + increase])
        require(area["patients"] == expected, "substituted patient")
        charged.append(("Aid", rank, 6, list(PARTY[1:])))
    else:
        require("aid" not in v, "unpaid Aid")
    used = [e for e in r["events"] if e["kind"] == "ward-spent"]
    if ward:
        require(
            "Death Ward" in prep[1]
            and v["ward"]["applied"] == 18
            and v["ward"]["expires"] == 28818
            and len(used) == int(v["ward"]["used"] is not None),
            "false ward",
        )
        if used:
            e = used[0]
            require(
                e["id"] == "Cleric"
                and e["left"] == 1
                and e["hp"] > 0
                and e["hp"] <= e["loss"]
                and v["ward"]["used"] == {"hp": e["hp"], "loss": e["loss"]},
                "repeated ward",
            )
        charged.append(("Death Ward", 4, 12, ["Cleric"]))
    else:
        require(not v["ward"] and not used, "free life")
    for (spell, level, start, targets), cost in zip(charged, v["casts"], strict=True):
        before = slots["Cleric"][level - 1]
        require(
            cost
            == {
                "id": "Cleric",
                "spell": spell,
                "rank": level,
                "start": start,
                "end": start + 6,
                "before": before,
                "after": before - 1,
                "recipients": targets,
            }
            and before > 0,
            "preparation payment",
        )
        slots["Cleric"][level - 1] -= 1
    for (t, maximum, _), actor in zip(base, r["begin"]["team"], strict=True):
        amount = 5 * (rank - 1) if rank and t != "Wizard" else 0
        require(
            slots[t] == actor[7] and actor[2] == maximum + amount,
            "reset after preparation",
        )
    for e in r["events"]:
        if e["kind"] == "attack" and e["target"] == "Wizard":
            require(e["ac"] == (16 if armor else 13), "armor absent during attack")
    return 18


def inspect(mode, k, r):
    q = r["request"]
    offset = prelude(q, r)
    combat.roster(q, r)
    req = q["request"]
    rolls = archive.verify_words(q, "separate", r["words"])
    require(
        all(
            x[0] == "entry" or x[4] != "other" or x[5:] == ("wish-stress", "Wizard", 0)
            for x in rolls
        ),
        "unknown random action",
    )
    grid.consistent(
        "rejected" not in r["geometry"], r["geometry"].get("rejected", "unbound route")
    )
    require(
        r["initial"]
        == [
            [
                t,
                {
                    "x": x,
                    "y": y,
                    "zone": "F1" if y < 0 else "F2",
                    "w": floor.WIDTH.get(t, 1),
                },
            ]
            for t, (x, y) in floor.FLOOR.items()
        ],
        "changed entry",
    )
    pos = dict(r["initial"])
    hp = {m[0]: m[2] for m in r["begin"]["team"]}
    hp.update(
        {D: 111, S: 262, **dict.fromkeys(GUARDS, 168), **dict.fromkeys(LICH, 315)}
    )
    caps = hp.copy()
    caps[D] = 222
    slots = {t[0]: list(t[7]) for t in r["begin"]["team"]}
    order = [t["id"] for t in r["events"][0]["order"]]
    require(
        len(order) == 10
        and set(order) == set(pos)
        and r["events"][0]["kind"] == "initiative",
        "initiative changed",
    )
    paid = Counter((i, a, s) for _, i, _, a, s, _, _ in r["paid"])
    used = set()
    dates = {(i, actor): [] for i in range(1, r["round"] + 1) for actor in order}
    for t, n, owner, id0, spell, rank, channel in r["paid"]:
        require(
            t == offset + 6 * (n - 1) + order.index(owner) * 6 // 10
            and id0 in PARTY
            and (owner == id0 or channel == "reaction"),
            "lost payment turn",
        )
        dates[n, owner].append((id0, rank))
        if id0 == "Wizard" and rank == 9 and req["reserve"]:
            require(
                spell == "Wish"
                or spell == "Wish (Resurrection)"
                or any(
                    e["kind"] == "first-arrival" and e["at"] <= t for e in r["events"]
                ),
                "spent reserve outside room",
            )
    retired = set()
    dead = set()
    stable = {}
    seen = set()
    warned = set()
    current = None
    freed = False
    entered = None
    alarm = False
    room = False
    paused = False
    retreat = False
    moved = 0
    turn = -1
    carrier = D
    assigned = "Rogue"
    edges = []
    exit_reason = None
    hero_spent = False
    snapshots = {v["round"]: v for v in r["views"]}
    reaction = True
    casting = None
    castUsed = False
    overlap = set()
    elf = False

    def finish():
        if current is None:
            return
        if current in PARTY:
            shared = tuple(n for n in PARTY if n != current and pos[n] == pos[current])
            for t in shared:
                # XPHB p.25 checks the creature whose turn ends. Its
                # companion need not already be unconscious. Any standing
                # turn ending in shared space is still rejected here.
                grid.consistent(
                    frozenset((current, t)) in overlap and not hp[current],
                    "voluntary overlap or recovery not handled",
                )
            check_body(pos[current], pos, retired, current, shared)
        for actor, rank in dates[n, current]:
            if rank:
                slots[actor][rank - 1] -= 1
        if n in snapshots and (turn % 10 == 9 or exit_reason):
            v = snapshots.pop(n)
            require(
                v["now"] == at
                and v["dragon"]["hp"] == hp[D]
                and v["dragon"]["alive"] == (hp[D] > 0)
                and (v["dragon"]["bonds"] == "unbound") == freed
                and v["cleared"] == (len(retired) == 5)
                and v["delivered"] == (carrier == assigned)
                and all(
                    a[2] == hp[a[0]]
                    and a[3] == (a[0] in dead)
                    and a[4] == (a[0] in stable)
                    and a[7] == slots[a[0]]
                    for a in v["team"]
                ),
                "unverified checkpoint",
            )

    for event in r["events"][1:]:
        kind = event["kind"]
        who = event.get("id")
        if kind == "door-turn":
            finish()
            turn += 1
            n = 1 + turn // 10
            at = offset + 6 * (n - 1) + turn % 10 * 6 // 10
            current = order[turn % 10]
            require(
                current == who
                and event["hp"] == hp[who]
                and event["dragon"] == hp[D]
                and event["place"] == pos[who]
                and event["alive"] == [a for a in PARTY if hp[a] > 0],
                "turn discontinuity",
            )
            main = bonus = False
            carry = 0
            left = 120 if who == S else 40 if who in GUARDS else 30
            dragon_left = 40
            dragon_carry = 0
            if who == S:
                reaction = True
        require(
            event["at"] == at and event["round"] == n and event["owner"] == current,
            "wrong initiative tick",
        )
        bounds.check_floor(event)
        if kind == "main":
            require(who == current and not main and hp[who] > 0, "free primary action")
            main = True
            if event["what"] == "Dash: pursue":
                left += 30
        elif kind == "stand":
            left -= 15
            grid.consistent(event["left"] == left, "unpaid stand")
        elif kind == "run-plan":
            require(
                who == current
                and pos[who] == event["start"]
                and pos[who]["zone"] == "F1"
                and event["available"] == left
                and (retreat or {S, *GUARDS} <= retired),
                "premature pursuit",
            )
            require(
                event["allowance"]
                == left + 30 * (int(event["main"]) + int(event["useBonus"])),
                "impossible allowance",
            )
        elif kind == "cunning-dash":
            require(
                not bonus
                and req["sprint"]
                and who == current == "Rogue"
                and event["speed"] == 30
                and not event["bonusLeft"],
                "unpaid Dash",
            )
            bonus = True
            left += 30
        elif kind == "blink":
            require(
                req["blink"]
                and who == current
                and who in warned
                and not bonus
                and who not in used
                and paid[n, who, "Misty Step"]
                and "Misty Step" in r["begin"]["prepared"][PARTY.index(who)],
                "unpaid blink",
            )
            origin, dest = event["from"], event["to"]
            grid.consistent(
                origin == pos[who]
                and origin["zone"] == dest["zone"] == "F1"
                and distance(mode, origin, dest) == event["feet"] <= 30
                and (
                    origin["y"] == dest["y"] <= -8
                    or origin["x"] == dest["x"]
                    and abs(dest["x"]) <= 1
                ),
                "unseen destination",
            )
            check_body(dest, pos, retired, who, ())
            pos[who] = dest
            bonus = True
            used.add(who)
        elif kind == "move":
            require(current == who and hp[who] > 0, "inactive mover")
            carry = step(
                mode,
                who,
                pos,
                retired,
                dead,
                event["to"],
                carry,
                left,
                event["left"],
                PARTY if who in PARTY else (),
            )
            left = event["left"]
            moved += 1
        elif kind == "opportunity":
            require(
                hp[who] > 0
                and current == who
                and reaction
                and S not in retired
                and event["taken"] == req["react"],
                "reaction unavailable",
            )
            origin, pos0, to = event["origin"], event["from"], event["to"]
            grid.consistent(
                origin == pos[S]
                and pos0 == pos[who]
                and distance(mode, origin, pos0) == event["before"] <= 10
                and distance(mode, origin, {**to, "zone": origin["zone"]})
                == event["after"]
                > 10,
                "false trigger",
            )
            if event["taken"]:
                reaction = False
        elif kind == "after-reaction":
            require(
                who == current
                and event["hp"] == hp[who]
                and event["active"] == (hp[who] > 0),
                "interruption ignored",
            )
            if not event["active"]:
                for t in PARTY:
                    if t != who and pos[t] == pos[who]:
                        overlap.add(frozenset((who, t)))
        elif kind == "pursuit-crossing":
            origin, dest = event["origin"], event["dest"]
            width = origin["w"]
            charge = 5 * width * (1 + int(any(pos[a] == dest for a in dead)))
            grid.consistent(
                who == current
                and origin == pos[who]
                and origin["zone"] == "F1"
                and origin["y"] + width == 1
                and dest == {**origin, "y": 1, "zone": "F2"}
                and event["feet"] == charge <= left,
                "threshold charge",
            )
            check_body(dest, pos, retired, who, PARTY if who in PARTY else ())
            if who in PARTY:
                require(entered is not None, "first crossing not observed")
            edges.append([at, who])
            pos[who] = dest
            left -= charge
        elif kind == "retreat-ordered":
            require(
                set(GUARDS) <= retired and not retreat and S not in retired,
                "false retreat",
            )
            retreat = True
        elif kind == "alarm":
            require(retreat and not alarm and current == S, "unearned alarm")
            alarm = True
        elif kind == "heard-order":
            require(
                alarm and event["listeners"] == [t for t in PARTY if hp[t] > 0],
                "false warning",
            )
            warned.update(event["listeners"])
        elif kind == "regroup":
            require(
                req["pause"] and not paused and not entered and who in warned,
                "involuntary stop",
            )
            paused = True
        elif kind == "deliberate-wait":
            require(paused and main and who in warned, "false delay")
        elif kind == "activate":
            require(
                not room
                and hp[D] == event["hp"]
                and (hp[D] == 111 or req["activation"] == "arrival")
                and (
                    (event["cause"] == "regroup" and paused)
                    or (
                        event["cause"] == "entry"
                        and (who in PARTY or who == S and q["variant"] == "early")
                    )
                ),
                "premature activation",
            )
            room = True
        elif kind == "first-arrival":
            require(
                entered is None
                and room
                and current == who
                and who in PARTY
                and hp[who] > 0
                and event["hp"] == hp[D]
                and event["bonds"] == "bound"
                and (paused or req["activation"] != "room" or hp[D] == 111),
                "wrong entry HP",
            )
            ledger = deepcopy(slots)
            if bonus and who in used and paid[n, who, "Misty Step"]:
                # The teleport and entry occur inside the very same turn.
                (rank,) = [
                    p[5]
                    for p in r["paid"]
                    if p[1] == n and p[3] == who and p[4] == "Misty Step"
                ]
                ledger[who][rank - 1] -= 1
            require(
                event["team"]
                == [
                    [
                        t,
                        event["atDoor"] if t == who else pos[t],
                        hp[t],
                        t in dead,
                        ledger[t],
                    ]
                    for t in PARTY
                ],
                "reset at threshold",
            )
            entered = (who, at)
        elif kind == "pc-hit":
            require(
                who in PARTY and hp[who] == event["from"] and event["hp"] >= 0,
                "invented injury",
            )
            hp[who] = event["hp"]
            if event["dead"]:
                dead.add(who)
            if event["raw"] > 0:
                stable.pop(who, None)
        elif kind == "mortality":
            require(
                hp[who] == 0 and who not in stable and who not in dead,
                "false death check",
            )
            hp[who] = event["hp"]
            if event["dead"]:
                dead.add(who)
            if event["stable"]:
                stable[who] = at
        elif kind == "after-check":
            if event["success"]:
                stable[event["target"]] = at
        elif kind in ("pc-heal", "mass-heal-portion"):
            target = event["target"]
            require(
                target not in dead and event["healed"] <= caps[target] - hp[target],
                "healing overflow",
            )
            hp[target] += event["healed"]
            if hp[target]:
                stable.pop(target, None)
        elif kind == "hp":
            require(
                (
                    room
                    or req["activation"] == "arrival"
                    and current == S
                    and pos[S]["zone"] == "F2"
                )
                and hp[D] == event["from"]
                and 0 <= event["to"] <= 222,
                "invented dragon damage",
            )
            hp[D] = event["to"]
        elif kind == "unbound":
            require(not freed and entered and hp[D] == 222, "premature unbinding")
            freed = True
        elif kind == "enemy-damage":
            require(
                hp[who] == event["from"]
                and event["hp"] == max(0, hp[who] - event["amount"]),
                "enemy health mismatch",
            )
            hp[who] = event["hp"]
        elif kind == "enemy-defeated":
            require(not hp[who] and who not in retired, "duplicate defeat")
            retired.add(who)
        elif kind == "terminal":
            exit_reason = event["reason"]
        elif kind == "blast":
            require(
                req["blast"]
                and current == who == "Warlock"
                and main
                and paid[n, who, "Eldritch Blast"]
                and event["beams"] == 4
                and event["bonus"] == 5
                and event["pb"] == 6,
                "unqualified cantrip",
            )
            grid.consistent(
                distance(mode, pos[who], pos[event["target"]]) == event["feet"] <= 120,
                "blast range",
            )
        elif kind == "attack":
            grid.consistent(
                distance(mode, pos[who], pos[event["target"]]) == event["reach"],
                "attack range",
            )
            if event["action"] == "Departing reach":
                require(not reaction and who == S and req["react"], "unpaid reaction")
        elif kind == "rescue-decision":
            require(
                entered
                and event["signs"]["warning"] == ("Wizard" in warned)
                and rescue_audit.decision("regular", event["signs"])
                == event["normal"]
                == event["act"],
                "invisible information",
            )
        elif kind == "wish-attempt":
            require(
                not hero_spent
                and event["prior"] == 1
                and event["remaining"] == int(event["interrupted"]),
                "unpaid Wish",
            )
            if not event["interrupted"]:
                require(
                    paid[n, who, "Wish"]
                    and event["strain"]
                    and event["strain"]["lost"] == (event["strain"]["roll"] <= 33),
                    "missing price",
                )
                hero_spent = True
                for t, feet, before, cap, heal, after in event["changes"]:
                    grid.consistent(
                        distance(mode, pos[who], pos[t]) == feet <= 60, "remote Wish"
                    )
                    require(
                        after == cap == caps[t]
                        and before + heal == cap
                        and (t == D or before == hp[t]),
                        "misapplied Wish",
                    )
                    hp[t] = after
                    stable.pop(t, None)
        elif kind == "return-attempt":
            require(
                event["accepted"] == (None if event["stopped"] else req["acceptReturn"])
                and event["hp"] == hp[D]
                and (
                    event["route"] != "intervention"
                    or not q["control"]
                    and event["age"] < 60
                ),
                "unverified return",
            )
            grid.consistent(
                distance(mode, pos[who], pos[D]) == event["feet"] == 5, "remote revival"
            )
        elif kind == "rite-begin":
            require(
                who == current == S
                and not castUsed
                and event["target"] in dead
                and not casting,
                "unavailable corpse",
            )
            grid.consistent(
                distance(mode, pos[S], pos[event["target"]]) == event["feet"] <= 10,
                "ritual distance",
            )
            casting = [at, 0]
            castUsed = True
        elif kind == "rite-action":
            require(
                casting
                and current == S
                and event["elapsed"] == at - casting[0] == casting[1] * 6
                and event["count"] == casting[1] + 1 <= 10,
                "skipped concentrate",
            )
            casting[1] += 1
        elif kind in ("rite-countered", "rite-lost"):
            require(casting, "free interruption")
            casting = None
        elif kind == "rite-due":
            require(
                casting
                and casting[1] == 10
                and at - casting[0] >= 60
                and r["gap"] == "ghoul-turns",
                "instant ghoul",
            )
        elif kind == "advance-dragon":
            require(
                freed
                and room
                and req["mobile"]
                and event["origin"] == pos[D]
                and not elf,
                "bound movement",
            )
            extra = event["pounce"]
            require(extra == (current != D), "wrong action window")
            budget, prior = (20, 0) if extra else (dragon_left, dragon_carry)
            grid.consistent(event["budget"] == budget, "extra dragon movement")
            for m in event["moves"]:
                prior = step(
                    mode, D, pos, retired, dead, m["to"], prior, budget, m["left"], ()
                )
                budget = m["left"]
                moved += 1
            if not extra:
                dragon_left, dragon_carry = budget, prior
        elif kind == "Rend":
            grid.consistent(
                freed
                and hp[D] > 0
                and distance(mode, pos[D], pos[who]) == event["reach"] <= 15,
                "remote Rend",
            )
        elif kind == "visage":
            p = pos[D]
            require(
                freed and hp[D] > 0 and not elf and len(retired) == 5,
                "premature change",
            )
            grid.consistent(
                event["place"] == {**p, "x": p["x"] + 1, "y": p["y"] + 1, "w": 1},
                "teleported donor",
            )
            pos[D] = event["place"]
            elf = True
        elif kind == "assignment":
            require(
                elf
                and not seen
                and event["ready"] == (hp["Rogue"] > 0)
                and event["appointed"]
                == ("Rogue" if hp["Rogue"] > 0 else event["recipient"]),
                "unlicensed gift",
            )
            assigned = event["appointed"]
        elif kind in ("crystal-gift", "crystal-handoff"):
            t = event["to"]
            require(
                elf
                and carrier == current == event["from"]
                and hp[t] > 0
                and hp[carrier] > 0
                and event["receiver"]
                and event["reached"]
                and event["items"] == ITEMS
                and event["sourceRef"] == SOURCE
                and t not in seen
                and (not seen or t == assigned and len(seen) == 1),
                "invalid custody",
            )
            grid.consistent(
                event["contact"] == [pos[carrier], pos[t]]
                and distance(mode, pos[t], pos[carrier]) == event["feet"] == 5,
                "remote handoff",
            )
            carrier = t
            seen.add(t)
    finish()
    require(
        not snapshots
        and r["tape"] == r["views"][-1]["stamp"]
        and r["end"] == r["views"][-1]["team"]
        and at == r["now"]
        and n == r["round"]
        and r["edges"] == edges
        and pos == dict(r["loc"])
        and moved == r["geometry"]["steps"]
        and set(r["witnesses"]) == seen
        and [t["id"] for t in r["custody"]] == ITEMS
        and all(t["holder"] == carrier for t in r["custody"])
        and r["delivered"] == (carrier == assigned),
        "mismatched exit",
    )
    later(q, r, at, pos, dead, retired, stable, assigned, carrier)
