"""Reconstruct the route from the initial formation and the chronological events."""

from . import aftermath_audit as combat
from . import draw_report as draws
from . import grid_policy as grid
from .field_profiles import require
from .frontier_crown_report import DRAGON, PARTY

S = "Svalna"
GUARDS = ("abomination-west", "abomination-east")
LICH = ("lich-west", "lich-east")
SIDES = (*PARTY, *LICH, *GUARDS, S, DRAGON)
WIDTH = {S: 2, DRAGON: 3, **dict.fromkeys(GUARDS, 3)}
FLOOR = {
    "Wizard": (-21, -11),
    "Cleric": (-14, -11),
    "Warlock": (-12, -9),
    "Rogue": (-19, -9),
    LICH[0]: (-4, 11),
    LICH[1]: (4, 11),
    GUARDS[0]: (-8, -12),
    GUARDS[1]: (-3, -10),
    S: (0, -11),
    DRAGON: (-1, 10),
}


def point(p):
    return p["x"] * 5, p["y"] * 5


def cells(p):
    return {(p["x"] + i, p["y"] + j) for i in range(p["w"]) for j in range(p["w"])}


def open_cell(zone, x, y):
    if zone == "F1":
        return (-23 <= x <= 2 and -14 <= y <= -8) or (abs(x) <= 1 and -8 <= y <= 0)
    return zone == "F2" and 1 <= y <= 13 and abs(x) <= (1 if y == 1 else 4)


def distance(mode, a, b):
    grid.consistent(a["zone"] == b["zone"], "across wall")
    return min(
        combat.span(mode, [5 * (x - i), 5 * (y - j), 0])
        for x, y in cells(a)
        for i, j in cells(b)
    )


def inside(centre, token):
    return centre["zone"] == token["zone"] and any(
        (x - centre["x"]) ** 2 + (y - centre["y"]) ** 2 <= 16 for x, y in cells(token)
    )


def audit(mode, key, r):
    q = r["request"]
    combat.roster(q, r)
    draws.verify_words(q, "separate", r["words"])
    require(
        all(k[0] == "entry" or k[4] != "other" for k, _ in r["words"]),
        "unaudited randomness",
    )
    require(
        r["initial"]
        == [
            [
                id0,
                {
                    "x": x,
                    "y": y,
                    "zone": "F2" if y > 0 else "F1",
                    "w": WIDTH.get(id0, 1),
                },
            ]
            for id0, (x, y) in FLOOR.items()
        ],
        "different formation",
    )
    pos = dict(r["initial"])
    events = r["events"]
    order = [x["id"] for x in events[0]["order"]]
    require(
        events[0]["kind"] == "initiative"
        and set(order) == set(SIDES)
        and len(order) == 10,
        "lost initiative",
    )
    dead = set()

    def valid(id0, p, transit=False):
        w = WIDTH.get(id0, 1)
        obstacles = {
            k
            for name, other in pos.items()
            if name != id0
            and name not in dead
            and other["zone"] == p["zone"]
            and not (transit and name in PARTY)
            for k in cells(other)
        }
        return (
            p["w"] == w
            and not (cells(p) & obstacles)
            and all(open_cell(p["zone"], x, y) for x, y in cells(p))
        )

    grid.consistent(all(valid(n, pos[n]) for n in pos), "bad opening")
    for x, y, z, cost, n in r["ranges"]:
        grid.consistent(
            n > 0 and combat.span(mode, [x, y, z]) == cost, "range conflict"
        )
    step = 0
    turn = -1
    owner = None
    retreats = False
    edges = []
    hp = 111
    reason = None
    alarm = False
    active = set()
    lost = set()
    risk = False
    for e in events[1:]:
        k = e["kind"]
        name = e.get("id")
        if k == "door-turn":
            if turn >= 0 and owner in PARTY:
                grid.consistent(valid(owner, pos[owner]), "occupied end of turn")
            turn += 1
            owner = order[turn % 10]
            require(
                e["id"] == owner and e["place"] == pos[owner] and hp == e["dragon"],
                "discontinuous turn",
            )
            active = set(e["alive"])
            left = 120 if owner == S else 40 if owner in GUARDS else 30
            carry = 0
            acted = False
            extra = False
        require(
            e["owner"] == owner
            and e["round"] == 1 + turn // 10
            and e["at"] == 6 * (turn // 10) + (turn % 10) * 6 // 10,
            "wrong turn time",
        )
        if k == "main":
            require(owner == name and not acted, "duplicate main")
            acted = True
            if e["what"] == "Dash: pursue":
                require(
                    retreats and owner in PARTY, "pursuing before a visible trigger"
                )
                left += 30
        elif k == "stand":
            left -= 15
            grid.consistent(left == e["left"], "free stand")
        elif k == "cunning-dash":
            left += 30
            require(
                acted
                and not extra
                and name == owner == "Rogue"
                and q["sprint"]
                and retreats
                and not e["bonusLeft"]
                and e["speed"] == 30
                and left == e["left"],
                "free Cunning Action",
            )
            extra = True
        elif k == "enemy-defeated":
            require(name not in dead, "duplicate death")
            dead.add(name)
        elif k == "retreat-ordered":
            require(
                not retreats and set(GUARDS) <= dead and S not in dead, "early pursuit"
            )
            retreats = True
        elif k == "alarm":
            require(
                not alarm and owner == name == S and retreats and left < 120,
                "inaudible alarm",
            )
            alarm = True
        elif k == "move":
            _, who, a, b, prior, new, cost, budget = r["moves"][step]
            step += 1
            cur = pos[name]
            to = e["to"]
            passable = q["request"]["passAllies"] and name in PARTY
            slow = passable and any(pos[n] == to for n in lost)
            fee, after = combat.segment(mode, a, b, carry, int(slow))
            grid.consistent(
                owner == name == who
                and tuple(a) == point(cur)
                and tuple(b) == point(to)
                and cur["zone"] == to["zone"]
                and left == budget
                and prior == carry
                and new == after
                and fee == cost <= budget
                and left - cost == e["left"]
                and valid(name, to, passable)
                and valid(name, {**cur, "x": to["x"]}, passable)
                and valid(name, {**cur, "y": to["y"]}, passable),
                "inconsistent pursuit step",
            )
            if (
                name in PARTY
                and S not in dead
                and cur["zone"] == pos[S]["zone"]
                and distance(mode, cur, pos[S]) <= 10 < distance(mode, to, pos[S])
            ):
                risk = True
            carry = after
            left -= cost
            pos[name] = to
        elif k == "pursuit-crossing":
            cur = pos[name]
            grid.consistent(
                valid(name, cur, name in PARTY and q["request"]["passAllies"]),
                "occupied passage",
            )
            width = cur["w"]
            dest = e["dest"]
            grid.consistent(
                name == owner
                and e["origin"] == cur
                and e["from"] == cur["zone"] == "F1"
                and cur["y"] + width == 1
                and e["to"] == "F2"
                and dest == {**cur, "zone": "F2", "y": 1}
                and valid(name, dest)
                and left >= e["feet"] == width * 5,
                "unpaid threshold",
            )
            if (
                name in PARTY
                and S not in dead
                and pos[S]["zone"] == "F1"
                and distance(mode, cur, pos[S]) <= 10
            ):
                risk = True
            require(retreats and name in (*PARTY, S), "wrong entrant")
            edges.append([e["at"], name])
            pos[name] = dest
            left -= e["feet"]
        elif k == "attack":
            grid.consistent(
                distance(mode, pos[name], pos[e["target"]]) == e["reach"],
                "mispriced reach",
            )
        elif k == "area":
            center = e["center"]
            require(
                owner == name == "Wizard"
                and any(
                    p[:5] == [e["at"], e["round"], owner, name, "Fireball"]
                    for p in r["paid"]
                ),
                "unpaid Fireball",
            )
            grid.consistent(
                distance(mode, pos[name], {**center, "w": 1}) <= 120
                and not any(inside(center, pos[p]) for p in PARTY)
                and e["targets"]
                == [
                    n for n in (*GUARDS, S) if n not in dead and inside(center, pos[n])
                ],
                "unverified sphere",
            )
        elif k == "Divine Surge":
            centre = e["center"]
            grid.consistent(
                name == owner == S
                and len(e["targets"]) >= 3
                and all(n in active and inside(centre, pos[n]) for n in e["targets"])
                and distance(mode, pos[S], centre) <= 120,
                "unverified surge",
            )
        elif k == "pc-hit":
            if e["hp"] == 0:
                active.discard(name)
            if e["dead"]:
                lost.add(name)
        elif k == "mortality":
            if e["dead"]:
                lost.add(name)
        elif k == "dragon-damage":
            require(
                any(m == S for _, m in edges)
                and (
                    owner in LICH
                    and q["activation"] == "threshold"
                    or owner == S
                    and q["activation"] != "room"
                ),
                "untriggered damage",
            )
            hp = max(0, hp - e["amount"] + e["tempSpent"])
            require(hp == e["hp"], "wrong dragon health")
        elif k == "terminal":
            reason = e["reason"]
    require(
        turn >= 0
        and events[-1]["at"] == r["now"]
        and events[-1]["round"] == r["round"]
        and len(r["moves"]) == step
        and r["edges"] == edges
        and r["loc"] == [[n, pos[n]] for n in SIDES]
        and r["dragon"]["hp"] == hp
        and r["dragon"]["alive"] == (hp > 0),
        "incomplete endpoint",
    )
    require(
        (reason == "arrival") == bool(edges and edges[-1][1] in PARTY)
        and (reason == "corpse") == bool(r["gap"])
        and (reason != "corpse" or lost)
        and (reason is None) == r["paused"]
        and (not r["paused"] or r["round"] == 24),
        "wrong stop",
    )
    require(
        not any(
            who == "Wizard" and rank == 9 and q["plan"] == "save"
            for _, _, _, who, spell, rank, _ in r["paid"]
        ),
        "spent protected slot",
    )
    return risk
