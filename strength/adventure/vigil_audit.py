"""Check the information, timing, custody and costs without running the JS policy."""

import itertools
from collections import Counter
from functools import lru_cache

from . import grid_audit as geom
from . import grid_policy as grid
from . import perch_audit as prior
from . import perch_window as window
from .field_profiles import require
from .perch_audit import HOME, NODES, PEOPLE, POS, SPOT, A, B, D, G, H, W
from .treasury_account import LOOT, WALK, range_to
from .treasury_sight import TARGET

BOSS = "Sablewing"
PILE = NODES[-1]
BANK = [375, 470, 0]
RUSH = ("quick", "hands")


def order(m, key, f, post):
    phase, ref, _arm, _policy, seed = key
    d = post["defender"]
    c = f["record"]["combat"]
    release = d["release"]
    roll = prior.old.face(seed, "second")
    mod = 2 if ref else 3
    expected = sorted(
        [
            *c["order"],
            {
                "index": 4,
                "face": roll,
                "mod": mod,
                "total": roll + mod,
                "role": "second",
            },
        ],
        key=lambda a: (-a["total"], a["index"]),
    )
    roles = [a["role"] for a in expected]
    start, dragon, second = map(roles.index, ("pilot", BOSS, "second"))
    require(
        release == {"order": expected, "start": start, "dragon": dragon},
        "initiative not inherited",
    )
    exit_at = f["end"]["at"]
    require(
        d["epoch"] == {"when": exit_at, "round": c["round"]}
        and post["exitRound"] == c["round"],
        "wrong clock anchor",
    )
    early = (second - start) % len(roles) < (dragon - start) % len(roles)
    first = exit_at + 6 * (dragon < start)
    if phase in RUSH:
        require(
            post["sequence"]
            == {
                "first": early,
                "nextRound": second < start,
                "dragonNext": dragon < start,
            }
            and not post["aid"]
            and post["departed"]["at"] == exit_at + 6 * (second < start),
            "late call",
        )
        turns = [] if early else [first]
    else:
        when = post["end"]["at"]
        if post["departed"]:
            when = post["departed"]["at"]
            require(when == post["shore"]["at"] + 12, "unexpected waiting time")
            turns = list(range(first, when + int(dragon < start), 6))
        else:
            require(when == max(post["shore"]["at"], first), "unbounded idle")
            turns = list(range(first, when + 1, 6))
    require(
        [v["at"] for v in d["turns"]] == turns
        and all(
            v["round"] == c["round"] + (v["at"] - exit_at) // 6 for v in d["turns"]
        ),
        "extra or missed defender turn",
    )
    return early


def knowledge(m, key, q, r):
    phase, _ref, _arm, policy, _seed = key
    first = r["first"]
    f = first["after"]
    p = r["after"]
    d = p["defender"]
    prior_end = f["end"]
    reach = f["reach"]
    hand = reach["hand"]
    a = reach["alert"]
    loose = reach["discovery"]
    knew = bool(loose and loose["actor"] == B and loose["finding"] == "loose")
    drew = bool(hand and hand.get("control"))
    require(
        d["known"] == {"identification": knew, "drew": drew}
        and d["target"] == ((SPOT if drew else PILE) if knew else None),
        "leaked target",
    )
    zone = prior_end["gems"][1][1]
    truth = POS[zone]
    require(
        d["truth"] == truth and prior_end["gems"] == [[A, "cove", H], [D, zone, None]],
        "different physical position",
    )
    seen = []

    def add(at, op, point, kind="visitor"):
        seen.append({"at": at, "event": op, "point": point, "kind": kind})

    if a["trigger"] == "landing":
        add(a["at"], "arrival", TARGET)
    if a["trigger"] == "guide":
        for at, who, place, point, noticed, contacts in first["prior"]["last"][
            "observed"
        ]:
            if (at, who, noticed) == (a["at"], G, True) and place.startswith("B13-"):
                if any(
                    n == BOSS and found and set(ch) - {"hearing"}
                    for n, cover, feet, ch, found, result in contacts
                ):
                    add(at, "guide", point or POS[place])
                break
    if hand:
        own = hand["signals"][0]
        if own["blind"] or own["sight"]:
            add(hand["at"], "grip", LOOT, "gem")
        elif own["heard"]:
            add(hand["at"], "voice", TARGET)
    moves = []
    if drew:
        moves.append(("draw", hand["control"]["at"], WALK[0]))
    moves.extend(
        ("drop", t, POS[loc]) for t, _, _, loc, items, *rest in f["falls"] if D in items
    )
    c = f["record"]["combat"]
    end = {x[0]: x[-1] for x in c["final"]}
    for (event, t, pt), n in zip(moves, d["notices"], strict=True):
        # These observations all occurred below the lip and in blindsight.
        # Revisit this if a later batch supplies a genuinely obscured motion.
        flights = [
            v[4]["cells"][-1]
            for v in c["tape"]
            if v[2] == "flight"
            and v[3] == BOSS
            and f["record"]["started"]["at"] + (v[0] - 1) * 6 <= t
        ]
        eye = flights[-1] if flights else c["initial"][2][-1]
        grid.consistent(
            n["source"] == eye and eye[2] < 30 and range_to(m, eye, pt) <= 60,
            "unsupported object visibility",
        )
        require(
            (n["event"], n["at"], n["point"], n["visible"], n["kind"])
            == (event, t, pt, True, "gem"),
            "lost contact",
        )
        if phase != "notices":
            add(t, event, pt, "gem")
    for who in (B, G):
        grid.consistent(
            end[BOSS][2] < 30 and range_to(m, end[BOSS], end[who]) <= 60,
            "visitor outside blindsight",
        )
        add(prior_end["at"], "last-seen", end[who])
    require(seen == d["seen"], "foreign evidence")
    points = [s["point"] for s in seen if s["kind"] == "gem"]
    mode = q["world"]["situation"]["vigil"]
    require(
        mode == (policy if phase in ("main", "notices", "contrast") else "secure"),
        "unrequested defence",
    )
    if mode == "stay":
        goal, purpose = None, "stay"
    elif mode == "oracle":
        goal, purpose = truth, "secure"
    elif points:
        goal, purpose = points[-1], ("watch" if mode == "watch" else "secure")
    elif mode == "suspect":
        goal, purpose = LOOT, "secure"
    else:
        goal, purpose = seen[-1]["point"], "guard"
    require(
        d["plan"] == {"goal": goal, "purpose": purpose},
        "defence used hidden information",
    )
    return bool(points)


@lru_cache(maxsize=4096)
def flight(m, pt, goal, others, price, cells):
    window.verify_path(m, pt, goal, others, price, cells)
    return cells[-1]


def guard(m, f, p):
    d = p["defender"]
    c = f["record"]["combat"]
    pt = tuple(c["final"][2][-1])
    goal = d["plan"]["goal"]
    others = tuple(
        tuple(x[-1]) for x in c["final"] if x[0].startswith("mantle-") and x[1]
    )
    owner = None
    spent = False
    for n, v in enumerate(d["turns"]):
        grid.consistent(tuple(v["begin"]) == pt, "defender moved before acting")
        if not n and goal:
            path = v["flight"]
            grid.consistent(
                path["budget"] == 80 and not path.get("blocked"), "unresolved flight"
            )
            pt = flight(
                m,
                pt,
                tuple(goal),
                others,
                path["feet"],
                tuple(map(tuple, path["cells"])),
            )
        else:
            require("flight" not in v, "unplanned flight")
        distance = range_to(m, pt, d["truth"])
        grid.consistent(
            tuple(v["end"]) == pt
            and v["distance"] == distance
            and pt[2] < 30
            and distance <= 60
            and v["saw"],
            "unobserved reach",
        )
        if n:
            require(
                v["before"] == {"breath": spent, "legend": 4},
                "extra legendary action or recharge",
            )
        die = v["recharge"]
        require(
            (die is None) == v["before"]["breath"]
            and (die is None or 1 <= die <= 6)
            and v["breath"] == (die is None or die >= 5),
            "breath reset",
        )
        spent = v["breath"]
        if (
            not owner
            and d["plan"]["purpose"] == "secure"
            and distance <= 5
            and range_to(m, pt, goal) <= 5
        ):
            owner = {"at": v["at"], "zone": f["end"]["gems"][1][1], "key": v["held"]}
        else:
            require("held" not in v, "unearned custody")
    receipts = [e for e in p["entries"] if e[2] == "vigil-hold"]
    require(d["owner"] == owner and len(receipts) == int(bool(owner)), "wrong holder")
    if owner:
        zone = owner["zone"]
        t = owner["at"]
        require(
            receipts[0]
            == [
                None,
                owner["key"],
                "vigil-hold",
                None,
                t,
                t,
                None,
                [[D, zone, zone, None, "vigil-custody/" + zone]],
            ]
            and p["end"]["gems"][1] == [D, zone, "vigil-custody/" + zone],
            "item taken without an action",
        )
    return list(pt)


def pay(f, p):
    prior.paid(
        {
            "actions": p["entries"],
            "debits": p["debits"],
            "initial": f["end"],
            "end": p["end"],
            "record": p,
        }
    )
    bills = {v[1]: v for v in p["debits"]}
    actions = {v[1]: v for v in p["entries"]}
    require(
        not p["collision"]
        and not p["rankEligible"]
        and p["defeated"] == f["record"]["combat"]["defeated"]
        and BOSS not in p["defeated"]
        and not any(
            x[2] == "vigil-lift" for x in p["entries"] if p["defender"]["owner"]
        ),
        "unsupported branch",
    )
    casts = {}
    for v in p["events"]:
        if v["op"] not in ("door", "healing"):
            continue
        key = v["id"]
        who = v["who"]
        rank = v.get("rank", 3)
        ev = actions[key]
        require(
            ev[:6]
            == [
                who,
                key,
                *(
                    ["vigil-door", "main"]
                    if v["op"] == "door"
                    else ["vigil-heal", "bonus"]
                ),
                v["at"],
                v["at"],
            ],
            "wrong cast",
        )
        bill = bills[key]
        start = list(bill[4])
        start[rank - 1] -= 1
        require(
            bill[-1] == start and rank >= 3 and (who, v["at"]) not in casts,
            "unpaid spell or extra slot",
        )
        casts[who, v["at"]] = key
    require(
        set(casts.values())
        == {x[1] for x in p["entries"] if x[2] in ("vigil-door", "vigil-heal")},
        "cast omitted",
    )
    return actions


def departures(m, key, first, p, actions, early):
    phase, ref, _, plan, _seed = key
    quick = phase in RUSH
    f = first["after"]
    sequence = p["defender"]
    known = sequence["target"]
    ready = p["ready"]
    require(bool(known) == bool(ready) == bool(p["departed"]), "undeclared opportunity")
    doors = [e for e in p["events"] if e["op"] == "door"]
    require(doors == [x for x in (p["departed"], p["back"]) if x], "unrecorded cast")
    if not known:
        require(p["stage"] == "no-location" and not p["events"], "absent visual memory")
        return
    passenger = [W] if quick else [B] if plan == "alone" else [B, W]
    carriers = [k for k in passenger if k != W or not ref]
    require(
        ready["out"] == passenger[0]
        and ready["willing"] == passenger
        and ready["carriers"] == carriers
        and ready["returnTo"] == "cove",
        "wrong participants",
    )
    dest = SPOT if quick else known
    require(ready["destination"] == dest, "unsupported teleport destination")
    if quick:
        n = first["prior"]["next"]
        x = n["eye"]["picture"]
        word = f["reach"]["hand"]
        require(
            known == PILE
            and not word.get("control")
            and word["ended"] == {"cause": "out-of-range", "at": ready["at"]}
            and n["relay"]["feet"] == [-215, -380, 0]
            and n["eye"]["course"]["actor"] == W
            and x["to"] == SPOT
            and ready["cue"]
            == {
                "speaker": B,
                "object": D,
                "action": f["actions"][-1][1],
                "picture": x["id"],
                "hand": word["id"],
            }
            and f["actions"][-1][2:7]
            == ["cast:Dimension Door", "main", ready["at"], ready["at"], "cove"],
            "unearned signal",
        )
        require(early == (not sequence["turns"]), "initiative spoof")
    else:
        t = ready["at"]
        require(
            actions[ready["id"]]
            == [W, ready["id"], "vigil-agree", "exclusive", t - 6, t, dest, []]
            and t == doors[0]["at"]
            and t - 6 >= p["shore"]["at"],
            "missing meeting",
        )
    inside = (
        [WALK[0]]
        if quick
        else ([TARGET, WALK[0]] if dest == SPOT else [LOOT, [155, 110, 0]])[
            : len(passenger)
        ]
    )
    positions = dict(zip(passenger, inside, strict=True))
    strides = [a for a in p["events"] if a["op"] == "stride"]
    require(len(strides) in (0, 6) and (not strides or quick), "nonlocal walk")
    for j, step in enumerate(strides):
        grid.consistent(
            step["i"] == j
            and step["point"] == WALK[j + 1]
            and step["at"] == doors[0]["at"]
            and step["spent"] == 5 * (j + 1) <= step["cap"] == 30
            and step["carry"] == int(m == "alternating" and j == 5)
            and not prior.wall(step["point"])
            and actions[step["id"]][2:]
            == [
                "vigil-stride",
                "movement",
                step["at"],
                step["at"],
                NODES[j + 1],
                [[W, NODES[j], NODES[j + 1], None, None]],
            ],
            "unsupported step or movement reset",
        )
        positions[W] = step["point"]
    if quick:
        source = (
            sequence["turns"][-1]["end"]
            if sequence["turns"]
            else f["record"]["combat"]["final"][2][-1]
        )
        gaps = [range_to(m, source, pos) for pos in WALK[: len(strides) + 1]]
        provoked = any(x <= 10 < y for x, y in itertools.pairwise(gaps))
        swings = [v for v in p["tape"] if v[2] == "attack" and v[5] == "opportunity"]
        grid.consistent(
            len(swings) == int(provoked)
            and all(
                v[1:6] == [W, "attack", BOSS, W, "opportunity"]
                and v[0] == p["exitRound"] + int(p["sequence"]["nextRound"])
                for v in swings
            ),
            "wrong reaction opportunity",
        )
    for i, e in enumerate(doors):
        who = e["who"]
        party = e["list"]
        require(
            who in carriers
            and party[0] == who
            and sorted(party) == sorted(passenger)
            and e["rank"] >= 4
            and actions[e["id"]][6] == e["to"]
            and not e["obstruction"]
            and not e["dice"],
            "unwilling companion or failed teleport",
        )
        start = positions[who] if i else BANK
        arrival = inside if not i else [BANK if quick or who == B else [380, 470, 0]]
        if i and len(party) == 2:
            arrival.append(BANK if who == W else [380, 470, 0])
        origin = (PILE if strides else dest) if i else "cove"
        require(
            e["from"] == origin
            and e["to"] == ("cove" if i else dest)
            and (not i or e["at"] >= doors[0]["at"] + 6 * int(who == doors[0]["who"])),
            "same-turn return or false origin",
        )
        grid.consistent(
            e["points"] == arrival
            and e["start"] == start
            and geom.diff(start, arrival[0]) == e["offset"]
            and geom.span(e["offset"], m) == e["feet"] <= 500
            and (
                len(party) == 1
                or geom.span(geom.diff(*arrival), m) <= 5
                and geom.span(geom.diff(*inside), m) <= 5
            ),
            "invalid door geometry",
        )
        require(
            all(
                [k, origin, e["to"], None, None] in actions[e["id"]][-1] for k in party
            ),
            "passenger missing",
        )
    heals = [v for v in p["events"] if v["op"] == "healing"]
    hp = p["shore"]["people"][2][2]
    require(
        len(heals) == int(phase in ("healed", "contrast") and hp <= 36),
        "wrong medicine policy",
    )
    for x in heals:
        require(
            x["before"] == hp
            and x["after"] == hp + sum(x["dice"]) + x["mod"] <= 73
            and x["mod"] == 5
            and len(x["dice"]) == 6
            and all(1 <= die <= 4 for die in x["dice"])
            and x["who"] == B
            and x["at"] == ready["at"] - 6,
            "unpaid recovery",
        )


def combat(m, f, p, boss):
    # Merge the last combat snapshot and defender's uninterrupted actions.
    c = f["record"]["combat"]
    points = {u[0]: u[-1] for u in c["final"]}
    points[BOSS] = boss
    lost = set()
    flown = Counter()
    shots = Counter()
    stock = 4 if p["defender"]["turns"] else None
    # Restore remaining charges if the reserve arrived before the dragon.
    if stock is None:
        stock = 4
        for n, owner, event, *x in c["tape"]:
            if owner == BOSS:
                stock = 4
            if event == "legend":
                stock = x[2]
    origin = p["defender"]["epoch"]
    present = False
    spent = set()
    start = p["departed"]
    frame = None
    shields = []
    seen = set()
    for n, owner, op, *args in p["tape"]:
        t = origin["when"] + 6 * (n - origin["round"])
        if op == "round":
            require(t >= start["at"] and n not in seen, "extra round")
            seen.add(n)
            for who, _, _, _, gone, _, pos in args[1]:
                if (
                    who in points
                    and (not gone or who == BOSS)
                    and not who.startswith("mantle-")
                ):
                    grid.consistent(pos == points[who], "unpaid position change")
                points[who] = pos
            continue
        if op == "return-to-room":
            require(
                not present
                and start
                and t == start["at"]
                and args == [start["id"], start["to"], start["list"]],
                "extra trip",
            )
            present = True
            points.update(zip(start["list"], start["points"], strict=True))
            for step in p["events"]:
                if step["op"] == "stride":
                    points[W] = step["point"]
        require(present and owner, "out-of-room action")
        if owner == BOSS and frame != n:
            frame = n
            stock = 4
            require(
                not any(v["round"] == n for v in p["defender"]["turns"]),
                "two dragon turns",
            )
        if op == "flight":
            k, track = args
            require(k == owner, "flight outside turn")
            points[k] = prior.old.check_flight(track, points[k], m)
            prior.path_ok(k, track)
            flown[n, k] += track["feet"]
            grid.consistent(
                flown[n, k] <= track["budget"] == (80 if k == BOSS else 30),
                "excess flight",
            )
        elif op == "attach":
            points[args[0]] = points[args[1]]
        elif op == "breath":
            ray, targets, ds = args
            grid.consistent(
                owner == BOSS
                and len(ds) == 12
                and len(set(targets)) == len(targets) > 0
                and all(points[k] in ray["cells"] for k in targets)
                and all(
                    geom.span(geom.diff(ray["start"], v), m) <= 60 for v in ray["cells"]
                ),
                "bad breath",
            )
            require(not shots[n], "reused breath action")
            shots[n] = 3
        elif op == "legend":
            require(
                owner != BOSS and (n, owner) not in spent and 0 <= args[2] == stock - 1,
                "extra legendary action",
            )
            spent.add((n, owner))
            stock -= 1
        elif op == "attack" and args[0] == BOSS and args[2] == "rend":
            if owner == BOSS:
                shots[n] += 1
                require(shots[n] <= 3, "too many attacks")
            else:
                require((n, owner) in spent, "free attack")
            grid.consistent(
                range_to(m, points[BOSS], points[args[1]]) <= 10, "out of reach"
            )
        elif op == "shield":
            require(
                owner != W
                or not any(
                    v["who"] == W and v["at"] == t and v["op"] == "door"
                    for v in p["events"]
                ),
                "two spell slots in one turn",
            )
            shields.append([t, args[0], 1])
        elif op == "down" and args[0] in PEOPLE:
            lost.add(args[0])
        elif op == "dropped":
            require(args[0] in lost and args[1] in NODES, "unexplained drop")
            lost.remove(args[0])
        elif op == "left":
            require(
                p["back"] and p["back"]["list"] == args[0] and p["back"]["at"] == t,
                "missing passenger",
            )
            present = False
    require(
        not lost and shields == p["shields"] and present == (p["stage"] == "stranded"),
        "unresolved event",
    )


def result(f, p, events):
    stage = p["stage"]
    require(
        stage in ("installed", "no-location", "empty", "stranded")
        and all(x[2] or x[3] or x[4] for x in p["end"]["people"]),
        "unresolved final state",
    )
    home = p["end"]["people"]
    require(
        (stage == "stranded") == any(x[1] not in HOME for x in home)
        and bool(p["back"]) == (stage in ("installed", "empty")),
        "reversal of withdrawal",
    )
    lifts = [x for x in p["events"] if x["op"] == "lift"]
    drops = [x for x in p["tape"] if x[2] == "dropped" and D in x[5]]
    zone = f["end"]["gems"][1][1]
    require(
        len(lifts) == len(drops) + int(stage == "installed"), "unaccounted sapphire"
    )
    for i, e in enumerate(lifts):
        token = e["id"]
        who = e["who"]
        t = e["at"]
        require(
            e["zone"] == zone
            and events[token]
            == [
                who,
                token,
                "vigil-lift",
                "free",
                t,
                t,
                D,
                [[D, zone, zone, None, who]],
            ],
            "false pickup",
        )
        if i < len(drops):
            require(drops[i][3:5] == [who, zone], "wrong carrier fell")
    travel = [v for v in events.values() if v[2] == "journey"]
    install = [v for v in events.values() if v[2] == "install"]
    if stage != "installed":
        require(
            not travel
            and not install
            and p["end"]["gems"][0] == [A, "cove", H]
            and (p["defender"]["owner"] or p["end"]["gems"][1] == [D, zone, None]),
            "phantom handoff",
        )
        return
    carrier = lifts[-1]["who"]
    depart = travel[0][4]
    require(
        depart >= p["back"]["at"]
        and depart < prior.old.NIGHT
        and len(install) == 2
        and all(v[4:7] == [depart, depart + 8400, "square"] for v in travel)
        and p["end"]["gems"] == [[A, "vane", None], [D, "vane", None]],
        "missing journey",
    )
    for who, gem in ((H, A), (carrier, D)):
        chain = [
            (x[2], change[1:])
            for x in events.values()
            for change in x[-1]
            if change[0] == gem
        ]
        require(
            chain[-3:]
            == [
                ("journey", ["cove", "square", who, who]),
                ("move", ["square", "vane", who, who]),
                ("install", ["vane", "vane", who, None]),
            ]
            and any(
                v[0] == who and v[6] == gem and v[4] >= depart + 8400 for v in install
            ),
            "unpaid installation",
        )
    require(
        [D, zone, "cove", carrier, carrier] in events[p["back"]["id"]][-1],
        "no cargo on return",
    )


def check(m, key, q, r):
    f = r["first"]["after"]
    p = r["after"]
    if key[1] is not None:
        prior.fight(m, q, r["first"])
        prior.paid(f)
        n = r["first"]["prior"]["next"]
        require(
            not n["relay"]
            and not n["eye"]["sensor"]
            and n["shared"]["feet"]
            == [-215, -380, 0]
            == q["world"]["situation"]["packet"]
            and n["shared"]["sourceRef"] == "project:2D-common-survey-control"
            and n["charges"][0][3],
            "hidden survey",
        )
    early = order(m, key, f, p)
    knowledge(m, key, q, r)
    boss = guard(m, f, p)
    actions = pay(f, p)
    departures(m, key, r["first"], p, actions, early)
    combat(m, f, p, boss)
    result(f, p, actions)
