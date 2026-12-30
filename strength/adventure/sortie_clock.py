"""Continue the fort from an actual departure, with the first round's suffix intact."""

from collections import Counter
from copy import deepcopy
from unittest.mock import patch

from . import fort_aid
from . import sortie_board as board
from . import sortie_guard as guard
from .chain_catalog import require
from .fort_units import G, R
from .pyarados import NOR
from .sortie_snapshot import mark


def lineup(g):
    order = []
    for _, _, who in g.order:
        if who == "pair":
            order.extend(G)
        elif who == "command":
            order.append(g.boss)
        elif who == "guard":
            order.extend(range(g.boss + 1, g.boss + 5))
        else:
            order.append(who)
    require(len(set(order)) == len(order), "repeated turn")
    return order


def begin(split, placement, ammo=512, hold=False):
    g = deepcopy(split.field)
    require(mark(g) == split.origin, "different withdrawal")
    g.finished = None
    g.beginning = g.tick
    g.first_actor = g.owner
    g.charged = set(g.clock.acted)
    g.departed_ids = set(g.passengers) if split.evacuated else set()
    g.keep_barrier = False
    if split.evacuated:
        require((g.owner, g.tick) in g.charged and g.owner in g.passengers, "unknown initiative")
        for p in g.party[:4]:
            if p.i in g.departed_ids:
                p.active = False
                # Keep only an explicit concentration control. The arrival
                # branch independently checks whether the caster stayed up.
                if hold and p.focus and p.focus[0] == "Wall of Force" and split.home.party[p.i].awake:
                    g.keep_barrier = True
                else:
                    g.release(p)
                p.held.clear()
                p.pinned = None
                p.size = 0
        require(all(not h.active or h.life.dead for h in g.party[:4]), "unmarked survivor")
    guard.bridge(g, placement, ammo=ammo)
    g.actions = Counter()
    g.check_progress()
    return g


def expire(g, i):
    # The creature is no longer here. Process only the end of effects
    # tied to its old initiative. No reaction, attack, aura or free aid.
    p = g.party[i]
    if p.focus and p.focus[3] <= g.tick:
        g.release(p)
    for t in g.enemy.values():
        if t.grant == i:
            t.grant = None
        if t.stun and t.stun[:2] == ("ki", i):
            t.stun = None
        if t.slow == i:
            t.slow = None
        if t.chill == i:
            t.chill = None


def remaining(g, initial):
    order = lineup(g)
    if initial and g.departed_ids:
        k = order.index(g.first_actor)
        before = set(order[: k + 1])
        for uid in order:
            check = "command" if uid == g.boss else "guard" if type(uid) == int and uid > g.boss else uid
            require(((check, g.tick) in g.charged) == (uid in before), "incomplete initiative")
        return order[k + 1 :]
    return order


def step(g, initial=False, visitor=None):
    if not initial:
        g.tick += 1
        g.owner = "round"
        g.unplayed = set(range(len(g.party)))
        g.assigned.clear()
        if g.roofAt and g.tick > g.roofAt:
            g.enter()
    queue = remaining(g, initial)
    for uid in queue:
        if g.finished:
            break
        if uid in g.departed_ids:
            expire(g, uid)
            if visitor and visitor(g, uid):
                require(uid not in g.departed_ids, "cast without arrival")
                g.check_progress()
            continue
        if uid == g.boss + 1 and g.withdrawals < 3:
            g.withdraw()
        g.round_turn(uid)
        g.actions[uid] += 1
        g.check_progress()
    g.station.advance(1)
    g.audit()


def fate(g):
    if g.finished == "cleared":
        return "clear"
    if not any(p.active and (p.hp or p.life.dying) for p in g.party):
        return "fallen"
    return None


def outcome(g):
    agent = g.soldiers[0]
    team = [p for p in g.party[:4] if p.i not in g.departed_ids and p.active]
    return {
        "stop": g.finished,
        "tick": g.tick,
        "delay": g.tick - g.beginning,
        "norHP": agent.hp,
        "norDead": int(agent.dead),
        "norStable": int(agent.stable),
        "norDying": int(agent.dying),
        "guards": sum(bool(p.hp) for p in g.soldiers[1:]),
        "guardDead": sum(p.dead for p in g.soldiers[1:]),
        "guardStable": sum(p.stable for p in g.soldiers[1:]),
        "guardDying": sum(p.dying for p in g.soldiers[1:]),
        "courtyard": g.withdrawals,
        "gate": g.room.gate.hp,
        "fiends": len(g.station.active),
        "remaining": 7 - len(g.station.defeated),
        "siege": g.enemy[R].hp,
        "blows": g.record["insideBlows"],
        "aid": g.record["insideAid"],
        "away": len(g.departed_ids),
        "present": len(team),
        "up": sum(int(p.hp > 0) for p in team),
        "troopTurns": sum(g.actions[g.office + j] for j in range(5)),
        "enemyTurns": sum(g.actions[uid] for uid in g.enemy),
    }


def continue_field(split, *, placement="opening", ammo=512, hold=False, visitor=None, limit=60):
    require(1 <= limit <= 160, "unbounded watch")
    g = begin(split, placement, ammo, hold)
    initial = bool(g.departed_ids)
    with patch.object(fort_aid, "footprint", board.zone):
        for _ in range(limit):
            if g.finished:
                break
            step(g, initial, visitor)
            initial = False
            end = fate(g)
            if end and not (end == "fallen" and visitor and visitor.pending):
                g.finished = "cleared" if end == "clear" else end
                break
    if not g.finished:
        g.finished = "window"
    require(
        g.charged <= g.clock.acted
        and g.station.aid_at == split.field.station.aid_at
        and not g.station.failed
        and g.soldiers[0] is g.station.roster[NOR],
        "reset station",
    )
    return g
