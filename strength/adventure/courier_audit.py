"""Re-price each committed move and check the custody chain, including a lost grip."""

from collections import Counter, defaultdict

from . import dens_grid as board
from . import grid_policy as grid
from .field_profiles import require
from .grasp_audit import dice
from .validation import digest

FIRST = "B6-gem"
STONE = "B13-gem"
HOME = "cove"
G = "rogue"
W = "wizard"
HOARD = "B13-hoard"
CELLS = (
    (165, 90),
    (165, 95),
    (165, 100),
    (160, 100),
    (155, 100),
    (155, 105),
    (150, 110),
)
NODES = (
    "B13-entry",
    "stop/B13-entry>B13-turn/1",
    "B13-turn",
    "stop/B13-turn>B13-cover/1",
    "B13-cover",
    "stop/B13-cover>B13-hoard/1",
    HOARD,
)


def prefix(r):
    f = r["first"]
    start = {k: v for k, v in f["initial"].items() if k != "prior"}
    return digest([{**f, "initial": start}, r["released"]])


def custody(r):
    c = r["carrierTest"]
    people = {x["id"]: x["where"] for x in r["released"]}
    alive = {x["id"]: x["hp"] for x in r["final"]}
    require(
        r["first"]["stop"] == "returned"
        and not r["first"]["faults"]
        and not c["rankEligible"]
        and len(people) == 4
        and set(people.values()) == {HOME}
        and (r["first"]["gem"]["at"], r["first"]["gem"]["holder"]) == (HOME, G),
        "unearned launch",
    )
    pos = {FIRST: (HOME, G), STONE: (HOARD, None)}

    def items():
        return [[k, *v] for k, v in pos.items()]

    caps = set()
    ops = {}
    installed = set()
    travelled = set()
    arrived = False
    sampled = False
    actor = c["room"]["id"]
    paid = []
    for t, token, who, op, ch, start, to, changes in c["timeline"]:
        require(token not in ops and t >= start, "unmatched receipt")
        ops[token] = [t, who, op, ch, to, changes]
        if ch in ("main", "bonus", "free"):
            require((who, t, ch) not in caps, "same action paid twice")
            caps.add((who, t, ch))
        if op == "haul-sample":
            require(
                not sampled
                and pos[FIRST] == (HOME, G)
                and who == actor
                and people[who] == HOME
                and ch == "main",
                "sample unavailable",
            )
            sampled = True
        if op == "journey":
            if not arrived:
                require(
                    c["before"] == items()
                    and dict(people) == {v["id"]: v["where"] for v in r["final"]},
                    "substituted party",
                )
                require(
                    all(
                        site == HOME and owner in people for site, owner in pos.values()
                    )
                    and all(alive.values())
                    and start == c["depart"] < r["first"]["night"],
                    "missing traveller or stone",
                )
                arrived = True
            require(
                to == "square"
                and t - start == 8400
                and t == c["returned"]
                and who not in travelled,
                "road clock",
            )
            travelled.add(who)
        if op == "install":
            require(
                travelled == people.keys()
                and ch == "free"
                and people[who] == "vane"
                and t >= c["returned"],
                "untimely installation",
            )
        for k, place, dest, before, after in changes:
            if k in people:
                require(
                    place == people[k] and before is None and after is None,
                    "traveller jumped",
                )
                people[k] = dest
                continue
            require(pos[k] == (place, before), "lost custody")
            if before != after:
                if op == "give":
                    require(
                        k == FIRST
                        and before == G
                        and after == "warlock"
                        and people[after] == place == HOME,
                        "wrong first handoff",
                    )
                elif op == "haul-pick":
                    require(
                        sampled
                        and k == STONE
                        and before is None
                        and after == actor == who
                        and place == HOARD
                        and token == c["room"]["carry"]
                        and not paid,
                        "free acquisition",
                    )
                    paid.append(token)
                elif op == "haul-drop":
                    require(
                        k == STONE and before == actor and not after and len(paid) == 1,
                        "invalid drop",
                    )
                    paid.append(token)
                else:
                    require(
                        op == "install"
                        and place == dest == "vane"
                        and before == who
                        and after is None
                        and k not in installed,
                        "different installation",
                    )
                    installed.add(k)
            pos[k] = (dest, after)
        for site, owner in pos.values():
            require(owner is None or people[owner] == site, "unaccompanied object")
    require(
        items() == c["after"]
        and (
            arrived
            or (
                c["before"] == items() and c["depart"] is None and c["returned"] is None
            )
        )
        and c["installed"] == arrived == (installed == {FIRST, STONE})
        and bool(paid) == bool(c["room"]["carry"])
        and bool(len(paid) == 2) == any(e["op"] == "drop" for e in c["room"]["events"]),
        "false delivery",
    )
    if not arrived:
        require(
            people == {x["id"]: x["where"] for x in r["final"]}, "unrecorded passenger"
        )
        if not alive[actor]:
            require(pos[STONE][1] != actor, "stone remained aloft")
    return ops


def movement(m, r, ops):
    f = r["route"]
    z = r["carrierTest"]["room"]
    actor = z["id"]
    flying = actor == W
    events = z["events"]
    depth = 0
    airborne = flying
    heights = {}
    transitions = {}
    stop = None
    for event in events:
        op = event["op"]
        if op == "stride":
            token = event["token"]
            nxt = event["n"]
            start = [*CELLS[depth], 5 if airborne else 0]
            end = [*CELLS[nxt], 5 if airborne else 0]
            grid.consistent(
                abs(nxt - depth) == 1
                and event["from"] == start
                and event["to"] == end
                and all(not board.wall(v) for v in board.sweep(start, end)),
                "store room movement",
            )
            require(
                [actor, NODES[depth], NODES[nxt], None, None] in ops[token][-1],
                "wrong room location",
            )
            transitions[token] = [start, end, event]
            depth = nxt
        elif op in ("land", "rise"):
            require(
                depth == 6 and flying and airborne == (op == "land"),
                "unsupported vertical",
            )
            heights[event["token"]] = event
            airborne = not airborne
        elif op == "pick":
            require(
                depth == 6
                and not airborne
                and event["token"] == z["carry"]
                and (not flying or event["burden"] <= 22.5),
                "unfunded pickup",
            )
        elif op == "identify":
            require(
                event["identified"]
                and event["depth"] == 0
                and event["at"]
                == z["arrived"]["t"]
                + (6 if not z["arrived"]["main"] and z["policy"] == "search" else 0)
                and (
                    (z["policy"] == "match" and event["token"] is None)
                    or (
                        z["policy"] == "search"
                        and ops[event["token"]][2:4] == ["haul-check", "main"]
                    )
                ),
                "unearned identification",
            )
        elif op == "threshold":
            require(
                depth == 0 and event["cargo"] == actor and airborne == flying,
                "unfunded escape",
            )
            stop = event
        elif op == "arrival":
            require(
                event["main"] == (event["budget"] == (60 if flying else 30))
                and event["point"] == [*CELLS[0], 5 if flying else 0]
                and event["spent"] <= event["budget"],
                "no action at arrival",
            )
        elif op == "left":
            require(stop and event["index"] > 17, "lost opposition")
    if z["arrived"]:
        require(z["completed"] == bool(stop), "incomplete room path")
    steps = {}
    if flying:
        for i, t, token, feet, odd, paid in f["legs"]:
            steps[token] = [i, t, feet, odd, paid]
    else:
        for q in f["log"]:
            if q["op"] == "walk":
                steps[q["token"]] = [
                    q["n"],
                    q["time"],
                    q["feet"],
                    q["carry"],
                    q["paid"],
                ]
    assigned = defaultdict(list)
    for token, (t, who, op, ch, _, _) in ops.items():
        if who == actor and (
            op in ("haul-step", "haul-altitude", "wing-fly", "road-step", "dash")
        ):
            assigned[t].append((token, op, ch))
    at = board.COVE
    observed = False
    for t, origin, end, spent, limit in f["turns"]:
        require(origin == at, "inconsistent crossing")
        budget = 60 if flying else 30
        total = odd = 0
        for token, op, ch in assigned.get(t, []):
            if op == "dash":
                require(
                    ch == "main" and budget == (60 if flying else 30), "unexpected dash"
                )
                budget *= 2
            else:
                require(ch == "movement", "wrong step payment")
                if op == "haul-altitude":
                    change = heights.pop(token)
                    total += 5
                    grid.consistent(
                        total == change["paid"] and budget == change["budget"],
                        "missing altitude",
                    )
                elif op == "haul-step":
                    a, b, event = transitions.pop(token)
                    ft, odd = board.price(m, a, b, odd)
                    total += ft
                    grid.consistent(
                        (ft, odd, total, budget)
                        == (
                            event["feet"],
                            event["carry"],
                            event["paid"],
                            event["budget"],
                        ),
                        "lost indoor cost",
                    )
                else:
                    i, when, expected, phase, amount = steps.pop(token)
                    outward = i > at
                    a = board.TRACK[at][:]
                    b = board.TRACK[i][:]
                    if flying:
                        for index, v in ((i, b), (at, a)):
                            v[2] = (
                                0
                                if index >= 51
                                else 10
                                if outward and 18 <= index <= 35
                                else 5
                            )
                    ft, odd = board.price(m, a, b, odd)
                    total += ft
                    grid.consistent(
                        (ft, odd, total, t) == (expected, phase, amount, when)
                        and abs(at - i) == 1
                        and (
                            max(at, i) > 66
                            or all(not board.wall(q) for q in board.sweep(a, b))
                        ),
                        "wrong step outside",
                    )
                    at = i
                    if i == 2 and z["arrived"] and not observed:
                        grid.consistent(
                            (t, total, budget)
                            == (
                                z["arrived"]["t"],
                                z["arrived"]["spent"],
                                z["arrived"]["budget"],
                            ),
                            "changed arrival budget",
                        )
                        observed = True
            grid.consistent(total <= budget, "movement overspent")
        grid.consistent(
            (at, total, budget) == (end, spent, limit), "wrong turn remainder"
        )
    require(
        not steps
        and not transitions
        and not heights
        and bool(z["arrived"]) == observed,
        "unpaid movement",
    )


def floor(r):
    f = r["route"]
    seed = r["seed"]
    require(
        f["id"] in ("rogue", "cleric") and f["hideLog"] and len(f["hideLog"]) <= 2,
        "undeclared scout",
    )
    mod = 7 if f["id"] == "rogue" else 2
    for i, x in enumerate(f["hideLog"], 1):
        require(
            x["face"] == dice(seed, "road/hide", i, 20)
            and x["mod"] == mod
            and x["total"] == x["face"] + mod
            and (i == 1 or f["hideLog"][0]["total"] < 15),
            "stealth retaken",
        )
    if f["join"]:
        q = f["join"]
        require(
            q["foe"]
            == f["post"]["activation"]["total"]
            == dice(seed, "inbound/foe", 1, 20) + 4
            and q["hero"]
            == dice(seed, "inbound/hero", 1, 20) + mod - (4 if mod == 7 else 0)
            and q["first"] == (q["hero"] > q["foe"]),
            "new initiative",
        )
    counts = Counter()
    paid = None
    for v in f["log"]:
        if v["op"] == "light":
            require(v["time"] == f["light"] and v["i"] == 51, "unproven lamp")
        if v["op"] == "walk" and v["n"] < 51:
            require(
                f["light"] and f["light"] <= v["time"] < f["light"] + 3600,
                "moved in darkness",
            )
        if v["op"] == "acid":
            require(board.water(board.TRACK[v["i"]]), "not over acid")
            k = v["kind"]
            ds = [dice(seed, "road/acid/" + k, counts[k] + n, 10) for n in (1, 2)]
            counts[k] += 2
            require(v["ds"] == ds, "unknown acid roll")
            paid = sum(ds)
        elif paid is not None:
            require(
                v["op"] == "harm" and v["label"] == "acid" and v["value"] == paid,
                "no acid payment",
            )
            paid = None
    require(paid is None, "missing hazard")


def check(m, j, r):
    require(
        r["seed"] == j[-1]["world"]["seed"]
        and not j[-1]["world"]["survey"]
        and all("Dimension Door" not in a["prepared"] for a in r["released"]),
        "unexpected travel ability",
    )
    ops = custody(r)
    movement(m, r, ops)
    if r["carrierTest"]["room"]["id"] != W:
        floor(r)
