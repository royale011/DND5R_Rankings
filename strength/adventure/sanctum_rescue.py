"""Resolve the immediate tail of the same initiative before allowing a party to leave."""

from strength.adventure import sanctum_clash as fight
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest


def restore(row, i):
    (
        name,
        hp,
        dead,
        stable,
        failed,
        slots,
        surge,
        wind,
        reroll,
        used,
        passed,
        prone,
        lost,
        bonus,
    ) = row
    p = fight.Actor(name, i, bonus)
    require(
        0 <= hp <= p.life.maximum
        and not (hp and (dead or stable or passed or failed))
        and not (dead and stable),
        "invalid health",
    )
    (
        p.life.hp,
        p.life.dead,
        p.life.stable,
        p.life.passed,
        p.life.failed,
        p.life.prone,
    ) = hp, dead, stable, passed, failed, prone
    require(
        0 <= surge <= p.surge and 0 <= wind <= p.wind and 0 <= reroll <= p.reroll,
        "invalid daily count",
    )
    p.surge, p.wind, p.reroll = surge, wind, reroll
    balance = p.slots.copy()
    require(len(used) == len({t for t, _, _ in used}), "duplicate slot-spell")
    for t, k, n in used:
        require(
            k in p.sheet["abilities"] and 0 < n <= len(balance) and balance[n - 1] > 0,
            "unpaid previous cast",
        )
        balance[n - 1] -= 1
    require(balance == slots, "lost previous debit")
    p.used = [x.copy() for x in used]
    p.slots = list(slots)
    p.floor_blade = tuple(lost) if lost is not None else None
    return p


def first_aid(p, q, people, spec):
    # The desk encounter has ended. Kas's original square is empty.
    if fight.watch.distance(spec.mode, p.pos, q.pos) <= 5:
        return (p.pos, 0)
    taken = {a.pos for a in people}
    for dest in (fight.watch.KAS, *fight.watch.POSTS, (3, 2), (5, 0)):
        if dest in taken or fight.watch.distance(spec.mode, dest, q.pos) > 5:
            continue
        if fight.watch.distance(spec.mode, p.pos, dest) == 5:
            return dest, 5
    return None


def rally(seed, spec, result, *, aid=True, teamwork=True, wait=True):
    """No one leaves during an attempted save. The enemy is already through the portal."""
    end, turn, hp, owner, heard, _counts, order, rows, feet, posts, last = result
    require(
        end in ("theft", "departed-empty")
        and (end == "theft") == (owner == "Kas")
        and feet == fight.watch.walk(spec.mode)[-1]
        and spec.onwatch is None
        and sorted(order) == list(range(5))
        and not heard
        and hp > 0,
        "not a four-member exit",
    )
    people = [restore(v, i) for i, v in enumerate(rows)]
    for p in people:
        require(
            p.name == ("Ref" if p.i == spec.substitute else fight.PARTY[p.i]),
            "wrong team",
        )
        p.pos = tuple(posts[p.i])
    before = sum(not p.up for p in people)
    stream = fight.Stream(seed)
    journal = []
    cursor = order.index(last)
    r = turn
    for n in range(30):
        if all(p.up or p.life.dead for p in people):
            break
        cursor = (cursor + 1) % 5
        r += cursor == 0
        i = order[cursor]
        if i == 4:
            continue
        p = people[i]
        if p.life.dying:
            face = stream.number(f"watch/{r}/{i}/save/{i}", 20)
            p.life.death_save(face)
            journal.append([r, i, "save", face, p.life.hp, p.life.dead, p.life.failed])
        if not p.up or not aid:
            continue
        # Known, downed ally in this room. Use a slot only if needed on this turn.
        # Prefer an active Cleric over a duplicate spell, except if that Cleric is down.
        injured = [q for q in people if not q.up and not q.life.dead]
        if not injured:
            continue
        q = min(
            injured,
            key=lambda x: (x.life.stable, x.name != "Cleric", x.i),
        )
        d = fight.watch.distance(spec.mode, p.pos, q.pos)
        now = f"rescue/{r}/{i}"
        if (
            p.name == "Cleric"
            and p.rank(1)
            and d <= 60
            and fight.watch.clear(p.pos, q.pos)
        ):
            rank = p.rank(1)
            p.pay("Healing Word", rank, now)
            amount = stream.dice(now + "/aid", rank * 2, 4) + p.sheet["stat"][4]
        elif (
            p.name == "Wizard"
            and p.rank(9)
            and not spec.reserve_ninth
            and (people[2].name != "Cleric" or not people[2].up)
            and d <= 60
            and fight.watch.clear(p.pos, q.pos)
        ):
            p.pay("Wish", 9, now)
            if (
                teamwork
                and len(injured) > 1
                and all(
                    fight.watch.distance(spec.mode, q.pos, t.pos) <= 30 for t in injured
                )
            ):
                # Ally-centred sphere. The spell has no additional requirement to see every target.
                amount = stream.dice(now + "/mass", 5, 8) + p.sheet["stat"][3]
                recipients = []
                for t in people:
                    if (
                        not t.life.dead
                        and fight.watch.distance(spec.mode, q.pos, t.pos) <= 30
                    ):
                        t.life.heal(amount)
                        recipients.append([t.i, t.life.hp])
                journal.append(
                    [r, i, "Wish", q.i, d, 9, "Mass Cure Wounds", amount, recipients]
                )
                continue
            amount = 70  # duplicate a sixth-level Heal, with no other benefit
        else:
            if teamwork and q.life.dying:
                move = first_aid(p, q, people, spec)
                if move:
                    dest, spent = move
                    # One interaction to sheath a blade if necessary. Never
                    # pay a second spell or touch a distant unconscious ally.
                    if p.life.prone:
                        p.life.prone = False
                        journal.append([r, i, "stand", 15])
                    p.pos = dest
                    check = (
                        stream.number(now + "/medicine/" + str(q.i), 20)
                        + p.sheet["medicine"]
                    )
                    if check >= 10:
                        q.life.stabilize()
                    journal.append([r, i, "medicine", q.i, spent, check, q.life.stable])
            continue
        q.life.heal(amount)
        journal.append([r, i, p.used[-1][1], q.i, d, p.used[-1][2], q.life.hp])
    lag = (r - turn) * 6
    # The project allows a one-hour delay. The party does not know the
    # rolls in advance and only waits in an actually safe aftermath.
    waiting = [p for p in people if p.life.stable]
    if (
        wait
        and waiting
        and all(p.life.stable or p.up for p in people)
        and any(p.up for p in people)
    ):
        for p in waiting:
            hours = stream.number(f"stable/{p.i}/wake", 4)
            journal.append([r, p.i, "wait", hours])
            if hours == 1:
                p.life.heal(1)
        lag += 3600
        r += 600
    full = all(p.up for p in people)
    armed = True
    if full:
        for p in people:
            if p.life.prone:
                journal.append([r + 1, p.i, "stand", 15])
            if p.floor_blade is not None:
                if fight.watch.distance(spec.mode, p.pos, p.floor_blade) > 5:
                    armed = False
                else:
                    journal.append([r + 1, p.i, "recover-blade"])
    # A three-minute conditional safe briefing, not a short rest. Charge
    # a separate round for standing / gathering equipment, plus separate
    # walks via the open S3 lane (one move per round).
    travel = 0
    if full:
        for p in people:
            path = fight.watch.PATH
            if p.pos in path:
                route = path[path.index(p.pos) :]
            else:
                route = (p.pos, *path)
            if len(route) > 1:
                # Everyone can traverse friendly cells. Do not end on one.
                price = fight.watch.walk(spec.mode, route)[-1]
                travel += 6 * ((price + 29) // 30 + 1)
    book = []
    for p in people:
        book.append(
            {
                "id": p.name,
                "hp": p.life.hp,
                "slots": p.slots,
                "surge": p.surge,
                "wind": p.wind,
                "reroll": p.reroll,
                "paid": p.used,
                "dead": p.life.dead,
                "stable": p.life.stable,
            }
        )
    return {
        "down": before,
        "ready": full and armed,
        "seconds": turn * 6 + lag + 6 + travel + 180,
        "source": digest(result),
        "first": last,
        "journal": journal,
        "crew": book,
    }
