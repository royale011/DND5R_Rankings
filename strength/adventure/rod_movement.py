"""Physical withdrawal immediately after the carrier spent the action on linking pieces."""

from strength.adventure.chain_catalog import read, require
from strength.adventure.ironrot_grid import gap
from strength.adventure.validation import digest


def authority():
    first = read("class/class-monk.json", "/classFeature/41")
    step = read("class/class-monk.json", "/classFeature/42")
    rogue = read("class/class-rogue.json", "/classFeature/27")
    monster = read("bestiary/bestiary-xmm.json", "/monster/397")
    require(
        [first["name"], step["name"], rogue["name"], monster["name"]]
        == ["Patient Defense", "Step of the Wind", "Cunning Action", "Shield Guardian"]
        and all("Disengage" in str(p) for p in (first, step, rogue))
        and "reach 10 ft" in str(monster["action"]),
        "different combat data",
    )
    return digest([first, step, rogue, monster])


def spend(p, allow):
    if not allow or not p.bonus or max(p.level("Rogue"), p.level("Monk")) < 2:
        return "risk", False
    p.bonus = False
    if p.level("Monk") >= 2 and p.stock["focus"]:
        p.debit("focus")
        return "wind", True
    return "disengage", False


def response(g, p, i, old, new):
    guard = g.guards[i]
    require(
        old == p.pos
        and g.sight(guard, p, 10)
        and gap(g.mode, guard.pos, new) > 10
        and p.pos[2] == 85
        and p.awake,
        "unverified reach",
    )
    key = f"link-reaction/{p.i}/{i}"
    face = g.advantage(key + "/hit")
    ac = p.ac + 5 * int(p.shield)
    total = face + 7
    total = g.contest(
        guard, p, key, None, face, 20, total, face == 20 or face != 1 and total >= ac
    )
    if (
        (face == 20 or face != 1 and total >= ac)
        and p.react
        and not p.shield
        and g.spell(p, "Shield", 1)
    ):
        p.react = False
        p.shield = True
        ac += 5
    amount = 0
    before = p.hp
    if face == 20 or face != 1 and total >= ac:
        n = 4 if face == 20 else 2
        amount = g.rng.dice(key + "/fist", n, 6) + 4 + g.rng.dice(key + "/force", n, 6)
        if p.react and p.level("Rogue") >= 5:
            p.react = False
            amount //= 2
        elif p.react and p.level("Monk") >= 3:
            p.react = False
            amount = max(
                0,
                amount
                - g.roll(key + "/deflect", 10)
                - p.card.stats[1]
                - p.level("Monk"),
            )
        g.wound(p, amount, key, "fist")
        if not p.hp:
            g.fall(p)
    g.orders.append(
        [g.turn, p.i, "response", i, guard.pos, old, new, face, before, amount, p.hp]
    )


def continue_move(g, p, prone, allow):
    require(
        p.pos[2] == 85 and not p.main and p.awake and not p.life.prone, "lost action"
    )
    paid = p.stock["focus"]
    style, dash = spend(p, allow)
    route = g.shaft[p.i]
    speed = max(p.speed, 60) if p.flying else p.speed
    spent = p.speed // 2 if prone else 0
    budget = speed * (1 + int(dash))
    # There is only one link action in this fight. Everyone else follows
    # the original Disengage policy. No other turn has spent these reactions.
    used = set()
    if g.line is not None and g.party[g.line].pos[2] == 0:
        g.line = None
    if g.knot and g.line is None and not p.flying:
        g.line = p.i
    rope = g.knot and g.line == p.i
    if not p.flying and p.h.running:
        last = route["steps"].index("rubble")
        p.ran = sum(route["costs"][p.path : last]) + spent <= budget and not g.occupied(
            p, route["cells"][last]
        )
    event = [g.turn, p.i, style, paid, p.stock["focus"], budget, spent, p.path]
    g.orders.append(event)
    while p.path < len(route["steps"]):
        j = p.path
        if route["steps"][j] == "shaft" and not (
            p.flying or p.ran or p.climbing or rope
        ):
            if g.jump(p):
                break
            g.steps["attemptClimb"] += 1
            q = p.h.entry.seat.actor["Athletics"]
            if max(q.floor, g.roll(f"climb/wall/{p.i}")) + q.modifier < 12:
                break
            p.climbing = True
        # A free ending must be reachable before crossing an ally.
        n = j + 1
        while n < len(route["steps"]) and g.occupied(p, route["cells"][n]):
            if route["steps"][n] == "shaft" and not (
                p.flying or p.ran or p.climbing or rope
            ):
                break
            n += 1
        if g.occupied(p, route["cells"][n]):
            break
        costs = [
            route["costs"][t]
            * (
                1
                + int(
                    not p.flying
                    and (
                        route["steps"][t] == "rubble"
                        or route["steps"][t] == "shaft"
                        and not (p.ran or p.h.climbing)
                    )
                )
            )
            for t in range(j, n)
        ]
        if sum(costs) + spent > budget:
            break
        # Do not enter an occupied square if a reaction could make the
        # mover stop there. Wait instead of assuming free co-occupancy.
        if style == "risk" and any(
            gap(g.mode, u.pos, route["cells"][at])
            <= 10
            < gap(g.mode, u.pos, route["cells"][at + 1])
            for at in range(j + 1, n)
            for i, u in enumerate(g.guards)
            if i not in used
        ):
            break
        for at, fee in enumerate(costs, j):
            dest = route["cells"][at + 1]
            if style == "risk":
                for i, u in enumerate(g.guards):
                    if (
                        i not in used
                        and g.sight(u, p, 10)
                        and gap(g.mode, u.pos, dest) > 10
                    ):
                        used.add(i)
                        response(g, p, i, p.pos, dest)
                        if not p.hp:
                            break
            if not p.hp:
                break
            p.path = at + 1
            p.pos = dest
            spent += fee
        if not p.hp:
            break
        if p.path == len(route["steps"]):
            g.out.add(p.i)
            p.active = False
            g.steps["lastExit"] = g.turn
            break
    event.extend([spent, p.path])
    require(spent <= budget and not p.main, "unpaid extra movement")
