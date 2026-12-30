"""Conditional last stretch only. No assumption about access back up the shaft."""

from copy import deepcopy
from unittest.mock import patch

from strength.adventure import exit_masks, watch_carry
from strength.adventure.chain_catalog import require


def eligible(state):
    _, second, third, dropped, crew = state
    return crew[second][6][2] == 0 and (dropped or crew[third][6])[2] == 0


def payer(p):
    healing = (
        p.stock["lay"]
        or p.stock["slotless"]
        or any(
            s in p.available and any(p.slots[level - 1 :])
            for s, level in (("Healing Word", 1), ("Cure Wounds", 1), ("Heal", 6))
        )
    )
    return (
        bool(healing),
        p.speed,
        p.h.entry.seat.actor["Medicine"].modifier,
        p.hp,
        -p.i,
    )


def move(g, p, target, allowance, log):
    """Known ground stretch only. A rescuer stops next to the first reachable patient."""
    a = p.pos[0]
    require(
        p.hp
        and p.active
        and p.pos[1:] == [0, 0]
        and -30 <= a <= 5
        and -30 <= target <= 5,
        "unsupported side path",
    )
    paid = 0
    end = a
    while end != target:
        x = end + (5 if target > end else -5)
        price = 5 if x == -30 else 10
        if paid + price > allowance:
            break
        if any(
            h is not p and h.active and not h.life.dead and list(h.pos) == [x, 0, 0]
            for h in g.party
        ):
            break
        paid += price
        end = x
    p.pos = [end, 0, 0]
    if end != a:
        log.append([g.tick, p.i, "move", a, end, paid, allowance])
    return end == target


def care(g, helper, locals_, log):
    """Old initiative and remaining actions. No new attackers in this conditional corridor."""
    for rd in range(1, 7):
        if not any(p.life.dying for p in locals_):
            break
        g.advance()
        g.turn += 1
        g.rng.round = g.turn
        for who in g.queue:
            if who == "defenders":
                continue
            p = g.party[who]
            if not p.active or p.pos[2] != 0 or p.life.dead:
                continue
            g.owner = p.i
            p.reset()
            p.main = True
            for t in g.party:
                t.spent = False
            if p.life.dying:
                face = g.roll(f"return/death/{rd}/{who}")
                bonus = g.aura(p)
                p.life.death_save(face, bonus)
                log.append(
                    [
                        g.tick,
                        p.i,
                        "death",
                        face,
                        bonus,
                        p.hp,
                        int(p.life.stable),
                        int(p.life.dead),
                    ]
                )
            if p is not helper or not p.awake:
                continue
            before = [q.hp for q in locals_]
            down = [q for q in locals_ if q.life.dying]
            if not down:
                continue
            q = min(down, key=lambda other: (g.dist(p, other), other.i))
            if g.dist(p, q) > 5:
                move(g, p, min(0, q.pos[0] - 5), p.speed, log)
            g.raise_one(p)
            if before != [q.hp for q in locals_]:
                log.append([g.tick, p.i, "heal", before, [q.hp for q in locals_]])
            if p.main and q.life.dying and g.sight(p, q, 5):
                stat = p.h.entry.seat.actor["Medicine"]
                face = g.roll(f"return/aid/{rd}/{p.i}")
                score = max(face, stat.floor) + stat.modifier
                if score >= 10:
                    q.life.stabilize()
                p.main = False
                log.append([g.tick, p.i, "medicine", q.i, face, score])
    require(not any(p.life.dying for p in locals_), "resolve lower saves")
    hours = 0
    for p in locals_:
        if p.life.stable:
            n = g.roll(f"return/stable/{p.i}", 4)
            hours = max(hours, n)
            log.append([g.tick, p.i, "wait", n])
            p.life.heal(1)
    g.tick += 600 * hours
    return hours


def leave(g, p, log):
    require(p.hp and p.active and p.pos[2] == 0, "cannot walk out")
    start = g.tick
    while p.pos[0] != -30:
        old = p.pos[0]
        g.tick += 1
        allowance = p.speed * (2 if not p.life.prone else 1)
        p.life.prone = False
        move(g, p, -30, allowance, log)
        require(old > p.pos[0], "no free path")
    g.out.add(p.i)
    p.active = False
    log.append([g.tick, p.i, "outside", start])


def search(g, p, log):
    # One sweep to the base of the shaft without jumping to the lost item.
    # Each square costs movement and a separate examination. Visible, unburied
    # magic items and the original carrier's accessible equipment are assumed.
    while True:
        x = p.pos[0]
        g.tick += 1
        log.append([g.tick, p.i, "look", x])
        if g.loose and g.dropped[0] == x:
            g.tick += 1
            require(
                g.dropped[1] == g.dropped[2] == 0 and not any(h.carry for h in g.party),
                "double third",
            )
            p.carry = True
            g.holding = p.i
            g.loose = False
            log.append([g.tick, p.i, "third", x])
        old = g.party[g.second]
        if old.life.dead and list(old.pos) == [x, 0, 0]:
            g.tick += 1
            g.second = p.i
            log.append([g.tick, p.i, "second", x, old.i])
        if x == 5 or (not g.loose and (p.i == g.second or g.second in g.out)):
            return
        require(move(g, p, x + 5, p.speed, log), "cannot search")


def follow(original):
    g = deepcopy(original)
    require(
        not g.teleported and g.out and not g.steps["delivered"] and g.steps["blast"],
        "different route",
    )
    actors = [p for p in g.party if p.i in g.out]
    require(
        all(p.hp and not p.active and list(p.pos) == [-30, 0, 0] for p in actors),
        "invalid helpers",
    )
    visible = [p for p in g.party if p.active and p.pos[2] == 0 and p.i not in g.absent]
    require(
        all(p.pos[1] == 0 and -30 < p.pos[0] <= 5 for p in visible),
        "nonlocal positions",
    )
    log = []
    before = [watch_carry.ledger(p) for p in g.party]
    outside = set(g.out)
    walking = next(
        (p for p in visible if p.awake and p.carry and p.i == g.second), None
    )
    helper = None
    wait = 0
    if walking:
        leave(g, walking, log)
    else:
        helper = max(actors, key=payer)
        helper.active = True
        g.out.remove(helper.i)
        wait = care(g, helper, visible, log)
        # Step outside before another person uses the same lane.
        leave(g, helper, log)
        for q in sorted(visible, key=lambda p: p.pos[0]):
            if q.hp:
                leave(g, q, log)
        if g.loose or g.second not in g.out:
            helper.active = True
            g.out.remove(helper.i)
            search(g, helper, log)
            leave(g, helper, log)
    g.steps["missingSecond"] = g.steps["missingStores"] = 0
    g.steps["pieceOut"] = int(not g.loose and g.holding in g.out)
    g.steps["left"] = len(g.out)
    require(
        outside <= g.out and g.steps["pieceOut"] and g.second in g.out,
        "lost item or walker",
    )
    recovery_at = g.tick
    after = [watch_carry.ledger(p) for p in g.party]
    # Damage was settled in the baseline, immediately before this continuation.
    with patch.object(g, "deadline", lambda: None):
        g.finish_walk()
    result = {
        k: g.steps[k]
        for k in (
            "pieceOut",
            "atDoor",
            "delivered",
            "crossed",
            "hours",
            "water",
            "food",
            "missingStores",
        )
    }
    result["dead"] = sum(p.life.dead for p in g.party)
    result["arrived"] = 0
    mask = exit_masks.census(g, result)
    return [
        original.tick,
        recovery_at,
        g.tick,
        helper.i if helper else -1,
        wait,
        g.second,
        g.holding,
        sorted(g.out),
        result,
        mask,
        log,
        before,
        after,
    ]
