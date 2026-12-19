"""Pair each actual arrival with its original paid opening. Preserve travel and elapsed effects."""

from copy import copy

from .chain_catalog import require
from .fort_map import shortest
from .watch_trail import ZERO


def regroup(game):
    require(game.finished == "cleared" and not any(q.life.dying for q in game.party), "unresolved passage")
    # Nearest of the four confirmed lane cells, then continue along
    # the road. Stagger noncoincident endpoints in marching order.
    dest = ((-1, ZERO + 13), (0, ZERO + 14), (-1, ZERO + 14), (0, ZERO + 13))
    ticks = 0
    for p, pos in zip(game.team, dest, strict=True):
        if not p.awake:
            continue
        route = shortest(game.mode, p.pos, 1, pos, 1, 5, limit=170, floor=game.floor)
        if not route:
            return None
        steps = route[1] + (5 if p.pos != pos else 0)
        steps += p.speed // 2 if p.life.prone else 0
        # The last step may be diagonal or cross a blocked corner.
        if route[0][-1] != pos:
            from .fort_map import travel

            try:
                full = travel(game.mode, (*route[0], pos), floor=game.floor)[0]
            except ValueError:
                return None
            steps = full + (p.speed // 2 if p.life.prone else 0)
        ticks = max(ticks, (steps + p.speed - 1) // p.speed)
    return ticks


def carry(actor):
    p = copy(actor)
    p.life = copy(actor.life)
    p.slots = list(actor.slots)
    p.stock = dict(actor.stock)
    p.held = {}
    p.used = list(actor.used)
    p.refilled = list(actor.refilled)
    p.active = bool(p.hp)
    require(not p.life.dying and (not p.hp or p.awake), "cannot assume recovery")
    p.stun = p.pinned = p.stopped_by = p.grant = p.studied = p.slow = p.chill = p.miss = p.weakened = None
    p.rage = p.sorcery = p.stood = 0
    p.spent = p.advantage = p.hindered = False
    p.blessed = None
    p.reset()
    if p.hp:
        p.life.prone = False
    p.focus = None
    p.check()
    return p


def ledger(actor):
    return (
        actor.life.hp,
        actor.life.maximum,
        actor.life.dead,
        actor.life.stable,
        actor.temp,
        actor.death_ward,
        tuple(actor.used),
        tuple(actor.slots),
        tuple(sorted(actor.stock.items())),
    )
