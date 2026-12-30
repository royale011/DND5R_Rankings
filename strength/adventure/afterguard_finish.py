"""Resolve the first feasible handoff. Never borrow a later recovery or a Long Rest."""

from . import afterguard_path as way
from . import afterguard_policy as rule
from . import afterguard_trace as prior
from .chain_catalog import require
from .station_events import ENEMIES


def supplies(g):
    return (
        tuple(
            (tuple(p.slots), tuple(p.used), tuple(p.refilled), tuple(sorted(p.stock.items())), p.life.dead)
            for p in g.party
        ),
        tuple(g.goods.bottles),
        g.owner_scroll,
        g.logbook["spentScroll"],
    )


def opening(g):
    if not g.room.gate.blocked:
        return 0
    # This one barricade survived the attack. Require the *original*
    # successful push, by an eligible PC, and a real walk. No new rolls.
    if not g.soldiers[0].hp:
        return None
    choices = []
    for p in g.party[:4]:
        if not p.awake:
            continue
        route = way.route(g, p, (2, 8))
        if not route:
            continue
        check = p.aid.hand.entry.seat.actor["Athletics"]
        faces = {
            int(key.rsplit("/", 1)[-1]): die
            for (key, n), die in g.access_rolls.items()
            if n == 20 and f"/access/push/{p.i}/" in key and key.startswith(f"fort/{g.tick - g.start}/")
        }
        if not faces:
            continue
        count = max(faces)
        if set(faces) == set(range(1, count + 1)) and all(
            (max(check.floor, v) + check.modifier >= 25) == (n == count) for n, v in faces.items()
        ):
            choices.append((p, route, count))
    if not choices:
        return None
    require(len(choices) == 1, "ambiguous lock")
    p, route, count = choices[0]
    way.go(g, p, route)
    # Request cooperation. Include any previous (even failed) lock actions.
    locks = sum(n == 20 and "/lock/" in k and k.startswith("fort/") for k, n in g.access_rolls)
    g.tick += 1 + locks + count
    g.room.gate.blocked = False
    g.open_passage()
    return count


def deliver(g):
    boss = g.party[g.boss]
    holder = g.party[g.courier]
    require(
        boss.awake and holder.active and not g.room.gate.blocked and g.station.defeated == ENEMIES,
        "missing witnesses",
    )
    taken = "own"
    p = holder
    if not holder.awake:
        pick = way.first(g, g.party[:4], holder.pos)
        if pick is None:
            return -1, "pack", -1, False
        p, trip = pick
        way.go(g, p, trip)
        require(g.sight_at(p.pos, 1, holder.pos, 1, 5), "no contact with pack")
        g.tick += 1
        taken = "dead" if holder.life.dead else "asleep" if holder.life.stable else "disabled"
    route = way.route(g, p, boss.pos)
    if not route:
        return -1, "path", -1, False
    way.go(g, p, route)
    require(p.i < 4 and p.awake and g.sight(p, boss, 5), "speaker cannot hand over stone")
    g.tick += 1
    for h in g.escorts:
        if h.life.dead:
            name = g.patrol[h.i]
            g.station.trail_alive = g.station.trail_alive - {name}
            g.station.trail_dead = g.station.trail_dead | {name}
    report = g.station.report(met=True, stone=g.rule.stone, offered=g.rule.stone)
    return p.i, taken, g.tick, bool(report["handed"])


def earliest(g, events, *, away, held=False):
    clear = prior.cleared_at(g)
    start = g.tick
    require(clear <= start and all(t > start for _, _, t in events.values()), "need prior recovery replay")
    proof = rule.inspect(g)
    schedule = {i: t for i, (_, _, t) in events.items()}
    patrol = way.watch(g, events) if events and proof.safe(start) else {}
    patrol_end = sum(patrol.values()) if patrol is not None else -1
    # Deliberately a sufficient bound even if a single guard has to visit
    # everyone in sequence. It must fit before anyone would wake.
    can_wait = bool(
        proof.safe(start, need_observer=True)
        and patrol is not None
        and (not schedule or start + patrol_end < min(s + rule.HOUR for s, _, _ in events.values()))
    )
    info = {
        "clear": clear,
        "ready": start,
        "watch": proof.observers,
        "care": patrol_end,
        "canWait": int(can_wait),
        "threats": proof.threats,
        "pending": proof.pending,
        "dying": proof.dying,
        "ongoing": proof.ongoing,
        "stable": len(events),
        "nor": g.boss,
        "courier": g.courier,
        "awake": sum(int(p.awake) for p in g.party[:4]),
        "door": int(g.room.gate.blocked),
        "pushed": 0,
        "action": -1,
        "finish": -1,
        "speaker": -1,
        "method": "none",
        "met": 0,
        "condition": "",
        "waited": 0,
        "woken": 0,
        "remaining": 0,
    }
    baseline = supplies(g)

    def result(label):
        require(supplies(g) == baseline, "restored resources or reversed casualties")
        info["condition"] = label
        info["remaining"] = sum(int(p.active and p.life.stable) for p in g.party[:4])
        return info

    if away:
        return result("away")
    if g.soldiers[0].dead:
        return result("nor-dead")
    if not proof.safe(start):
        return result("unsafe")
    for tick in rule.window(start, schedule.values(), proof.interruption):
        if tick > start and (not can_wait or not proof.safe(tick, need_observer=True)):
            return result("unsafe")
        g.tick = tick
        for i, t in schedule.items():
            if t != tick:
                continue
            p = g.party[i]
            require(p.active and not p.hp and p.life.stable and not p.life.dead, "interrupted stability")
            p.life.heal(1)
            info["woken"] += 1
        info["waited"] = tick - start
        if not (g.party[g.boss].awake and any(p.awake for p in g.party[:4])):
            continue
        holder = g.party[g.courier]
        if not holder.active:
            return result("absent")
        if held and holder.life.stable:
            continue
        info["action"] = tick
        count = opening(g)
        if count is None:
            return result("door")
        info["pushed"] = count
        speaker, method, finish, success = deliver(g)
        info.update(speaker=speaker, method=method, finish=finish)
        if finish < 0:
            return result(method)
        # Keep the first delegate, even if someone wakes up while they are en route.
        for i, t in schedule.items():
            if tick < t <= finish:
                g.party[i].life.heal(1)
                info["woken"] += 1
        info["met"] = int(proof.accepts(finish, delivered=success))
        return result("joined" if info["met"] else "unmet")
    return result("no-speaker")


def limits(r):
    # Artificial delivery deadlines are applied after the source-faithful run.
    for h in (1, 2, 3, 4):
        limit = r["clear"] + h * rule.HOUR
        yield h, int(r["met"] and r["finish"] <= limit), int(r["met"] and r["action"] <= limit < r["finish"])
