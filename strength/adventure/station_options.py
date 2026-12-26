"""Targeted continuations. Reuse the paid trip, turn order and all assault costs.

None of these controls changes the original estimates or provides a new draw.
"""

from collections import deque
from contextlib import contextmanager
from unittest.mock import patch

from strength.adventure import fort_encounter as battlefield
from strength.adventure import fort_map as board
from strength.adventure import sortie_board as layout
from strength.adventure import sortie_clock as clock
from strength.adventure import sortie_guard as force
from strength.adventure.chain_catalog import read, require
from strength.adventure.validation import digest

BOOK = (
    (
        "book/book-xdmg.json",
        "/bookData/0/data/2/entries/10/entries/1",
        "2cec330f59d8427331a4408273111fac97211e81e53071d7628ccd654ffcc3e6",
    ),
    (
        "adventure/adventure-aud.json",
        "/adventureData/0/data/4/entries/9/entries/4/entries/4/entries/0",
        "13287fb05592f64072106b7f9edcabb03a869dce5ecebd872764725fc43238b5",
    ),
    (
        "adventure/adventure-aud.json",
        "/adventureData/0/data/4/entries/9/entries/4/entries/6/entries/2",
        "979c658849ffca20c5b10c93c75b7ddb868b6a8f9b513d900dc812dc855a8bb1",
    ),
    (
        "bestiary/bestiary-xmm.json",
        "/monster/63",
        "367adc58b72e72dd33297dfacc2fce560854e0c80dbd88e4a7e1200780772928",
    ),
    (
        "adventure/adventure-aud.json",
        "/adventureData/0/data/4/entries/9/entries/4/entries/2/entries/1",
        "5430e8e945de9ca53efbbaa71cfcbe81cf90ae8d820a92578d27a34e43d54f02",
    ),
)


def source():
    require(
        all(digest(read(f, p)) == h for f, p, h in BOOK),
        "recheck door, troops and monster",
    )
    return BOOK


def escape(g, here):
    # A soldier choosing Disengage still has a speed of 30. The old route
    # already spent this turn's action, and reached its waypoint last turn.
    seen = [t for t in g.live() if g.sight_at(here, 1, t.pos, t.size, 500)]

    def safe(place, sources):
        return all(
            board.between(g.mode, place, 1, t.pos, t.size) > t.reach for t in sources
        )

    if here[1] > -7 or safe(here, seen):
        return None
    occupied = set(g.civilians) | {
        pt for h in g.present() if h.pos != here for pt in h.tiles
    }
    occupied.discard(here)
    paths = deque([(here,)])
    visited = {(here, 0): 0}
    while paths:
        path = paths.popleft()
        destinations = sorted(
            board.neighbours(path[-1], 1, g.floor),
            key=lambda x: (x[0][1], abs(x[0][0] - here[0]), x[0][0]),
        )
        for place, _, _, swept in destinations:
            if place[1] >= path[-1][1] or not occupied.isdisjoint(swept):
                continue
            if not g.sight_at(here, 1, place, 1, 30):
                continue
            route = (*path, place)
            distance, parity = board.travel(g.mode, route, 1, 0, floor=g.floor)
            if distance > 30 or distance >= visited.get((place, parity), 31):
                continue
            if safe(place, seen):
                return route, distance, safe(place, g.live())
            visited[place, parity] = distance
            paths.append(route)
    return None


def toward_door(g, p):
    # Approach the known mouth. Never query the position of the unseen defender.
    if set(p.tiles) & layout.MOUTH:
        return None
    if not p.can_move or not p.awake or p.move < 5:
        return None
    seen = {
        tile for u in g.present() if u is not p and g.sight(p, u) for tile in u.tiles
    } | set(g.civilians)

    # Prefer the open centreline over grazing the corner of an opaque wall.
    def width(v):
        dst = v[0]
        return (
            -len(set(board.cells(dst, p.size)) & layout.MOUTH),
            abs(p.pos[0] - dst[0]),
            dst,
        )

    for dest, _, _, swept in sorted(
        board.neighbours(p.pos, p.size, g.floor), key=width
    ):
        if not set(board.cells(dest, p.size)) & layout.MOUTH or not seen.isdisjoint(
            swept
        ):
            continue
        if not g.sight_at(p.pos, p.size, dest, p.size, 10):
            continue
        nodes = (p.pos, dest)
        cost, parity = board.travel(g.mode, nodes, p.size, p.parity, floor=g.floor)
        if cost <= p.move:
            return nodes, cost, parity
    return None


def attack_door(g, p, policy, events):
    if (
        policy not in ("force", "thunder", "axe")
        or p.i != "Garos"
        or not p.awake
        or g.target(p)
        or not g.room.gate.blocked
        or g.enemy["rendelith"].hp
        or not g.sight_at(p.pos, p.size, (2, 8), 1, 5)
    ):
        return False
    gate = g.room.gate
    require(gate.hp > 0 and not g.force, "unknown obstruction")
    if policy == "force":
        # Existing test_force convention for a larger stone door.
        face = g.roll("barricade/force")
        if face + 7 >= 25:
            gate.blocked = False
            g.open_passage()
        events.append(["force", g.tick, p.pos, face, not gate.blocked])
        return True
    for j in range(3):
        key = f"barricade/axe/{j}"
        face = g.advantage(key, p.hp * 2 <= p.life.maximum, False)
        hit = face + 7 >= 17
        factor = 2 if face == 20 else 1
        thunder = g.total(key + "/thunder", 3 * factor, 6) if hit else 0
        edge = (
            g.total(key + "/slashing", factor, 12) + 4 if hit and policy == "axe" else 0
        )
        old = gate.hp
        if hit:
            gate.apply(thunder + edge, g.tick, "thunder-axe")
        events.append([policy, g.tick, p.pos, face, thunder, edge, old, gate.hp])
        if not gate.blocked:
            g.open_passage()
            break
    return True


@contextmanager
def explore(policy, events):
    require(
        policy in ("prior", "longer", "yard", "step", "force", "thunder", "axe"),
        "other action",
    )
    advance = clock.continue_field
    previous = battlefield.Encounter.withdraw
    hit = force.Garrison.breach
    enemy = force.Garrison.enemy_turn

    def retreat(g):
        before = tuple(g.guardsOutside)
        previous(g)
        if policy != "yard":
            return
        for i, (old, now) in enumerate(zip(before, g.guardsOutside, strict=True)):
            if not old or now != old:
                continue
            leg = escape(g, now)
            if leg:
                path, paid, left = leg
                name = battlefield.COURT[i]
                events.append(["withdraw", g.tick, name, path, paid, left])
                if left:
                    g.station.retreat(name, out_of_reach=True)
                    g.guardsOutside[i] = None
                    g.withdrawals += 1
                else:
                    g.guardsOutside[i] = path[-1]
                g.civilians = [t for t in g.guardsOutside if t is not None]

    def reach(g, p):
        if (
            getattr(g, "extension", False)
            and not g.room.gate.blocked
            and not g.target(p)
        ):
            path = toward_door(g, p)
            if path:
                old = p.pos
                before = p.move
                g.walk(p, path)
                events.append(["advance", g.tick, p.i, old, p.pos, before - p.move])
                if not p.awake:
                    return
        return enemy(g, p)

    def breach(g, p):
        if getattr(g, "extension", False) and attack_door(g, p, policy, events):
            return True
        return hit(g, p)

    def later(*args, **kw):
        g = advance(*args, **kw)
        if policy in ("prior", "yard") or g.finished != "window":
            return g
        require(
            g.tick == g.beginning + 60 and not kw.get("visitor"),
            "not a free continuation",
        )
        events.append(
            ["old", g.tick, g.room.gate.hp, sorted(str(x.i) for x in g.live())]
        )
        g.extension = policy != "longer"
        g.finished = None
        with patch.object(clock.fort_aid, "footprint", layout.zone):
            for _ in range(100):
                clock.step(g)
                status = clock.fate(g)
                if status:
                    g.finished = "cleared" if status == "clear" else status
                    break
        if not g.finished:
            g.finished = "window"
        events.append(["end", g.tick, g.room.gate.hp, g.finished])
        require(
            g.charged <= g.clock.acted
            and not g.station.failed
            and g.station.aid_at == args[0].field.station.aid_at,
            "changed past",
        )
        return g

    with (
        patch.object(battlefield.Encounter, "withdraw", retreat),
        patch.object(force.Garrison, "enemy_turn", reach),
        patch.object(force.Garrison, "breach", breach),
        patch.object(clock, "continue_field", later),
    ):
        yield
