"""One witness per caster. Read the turn order from seen actions only."""

from collections import Counter
from dataclasses import dataclass

from . import lifeline_choice as rule
from . import lifeline_map as board
from . import timely_aid as aid
from .fort_map import shortest
from .secure_portal import TELEPORT
from .timely_order import Order


@dataclass
class Memory:
    tick: int
    harm: Counter


class Watch:
    def record_sight(self):
        self.loss = {}
        self.stops = {}

    def audience(self, t):
        if self.finished or self.committed_trip or self.owner not in self.enemy:
            return []
        e = self.enemy[self.owner]
        if not e.awake:
            return []
        return [
            i
            for i in self.witnesses
            if self.party[i].awake and self.sight(self.party[i], e, 120) and self.sight(self.party[i], t, 120)
        ]

    def damage(self, p, amount, source, kind, **kw):
        audience = self.audience(p) if p.card and p.hp else []
        hp = p.hp
        z = super().damage(p, amount, source, kind, **kw)
        if audience and hp > p.hp:
            self.seen(self.enemy[self.owner], p)
            for i in audience:
                key = i, self.owner
                if key not in self.loss or self.loss[key].tick != self.tick:
                    self.loss[key] = Memory(self.tick, Counter())
                self.loss[key].harm[p.i] += hp - p.hp
        return z

    def disable(self, p, condition):
        # Record a witnessed, actually incapacitating display. A single
        # target word is not evidence that it can be repeated.
        if p.card and p.awake and condition[0] == "dance":
            for i in self.audience(p):
                k = i, self.owner
                self.stops[k] = max(self.stops.get(k, 0), self.dist(self.enemy[self.owner], p))
                self.witnesses[i].observe(self.owner)
        return super().disable(p, condition)

    def aid_allies(self, p):
        # The inherited triage uses an unplayed-list tiebreak. Do not
        # infer who is about to act from unrevealed tickets.
        if self.finished:
            return super().aid_allies(p)
        old = self.unplayed
        self.unplayed = frozenset()
        try:
            return super().aid_allies(p)
        finally:
            self.unplayed = old


def order_for(g, p, foes, guards):
    if g.style == "noOrder":
        return Order(p.i)
    if g.style != "public":
        return g.witnesses[p.i]
    # Reveal a relative order of visible creatures, never a raw score.
    permitted = {h.i for h in (*g.team, *foes, *guards) if g.sight(p, h, 120)}
    ids = [i for i in g.queue if i in permitted]
    k = ids.index(p.i)
    obs = Order(p.i)
    for uid in ids[k + 1 :] + ids[:k]:
        obs.observe(uid)
    obs.start()
    return obs


def funds(g, h):
    # Next ordinary turn only. A reaction on the current turn cannot
    # spend a second slot now, and does not empty the following turn.
    if not h.active or h.vanish is not None or h.stun or h.rage or h.silenced:
        return None
    if TELEPORT in h.available and any(h.slots[6:]):
        return "spell"
    if g.owner_scroll == h.i:
        return "scroll"


def hazards(g, p, actor, foes, order):
    result = []
    for e in foes:
        r = g.witnesses[p.i].ranges.get(e.i, 0)
        effect = g.stops.get((p.i, e.i), 0)
        # Only immediate contact, demonstrated reach and visible ground.
        # No Monster Manual damage, recharge result or future target.
        contact = g.sight(e, actor, 5)
        known = g.sight(e, actor, max(5, r))
        control = effect > 0 and g.sight(e, actor, effect)
        if not (known or control):
            continue
        loss = g.loss.get((p.i, e.i))
        harm = max(loss.harm.values()) if known and loss else 0
        later = False if actor is p else order.before(actor.i, e.i)
        result.append(rule.Exposure(e.i, later, harm, control, contact))
    return tuple(result)


def help_return(g, p, foes, order):
    # There must be one specific fallen operator, a ready treatment,
    # a free way to get them up and a verified next turn before danger.
    # A patient still under control or beyond the group's current reach
    # is not this fallback. A later turn pays its own action.
    fallen = [q for q in g.team if not q.hp]
    if len(fallen) != 1:
        return None
    victim = fallen[0]
    if not funds(g, victim) or not board.covered(g, victim.pos, g.team):
        return None
    if any(order.before(victim.i, e.i) is not True for e in foes):
        return None
    for h in g.team:
        if not h.awake or order.before(h.i, victim.i) is not True:
            continue
        action = aid.plan(g, h, victim, p, current=h is p, bonus=h is not p or h.bonus)
        if not action or action.distance or action.risk:
            continue
        return h.i, victim.i, action.kind
    return None


def operator(g, p, h, foes, order):
    method = funds(g, h)
    if not method or not h.awake:
        return None
    threats = hazards(g, p, h, foes, order)
    leg = board.search(g, p, h, g.team, (), future=True)
    if not leg:
        return None
    return rule.Exit(h.i, method, h.hp, h.temp, threats, leg.crossing)


def join(g, p, guards, order, hazards):
    # Opportunity estimate only. No reserved enemy movement, allied
    # reaction or automatic success. Call.player_turn rechecks on site.
    if len(guards) != 3 or g.signal != p.i or not board.covered(g, p.pos, g.team):
        return None
    seen = [u for u in g.present() if g.sight(p, u, 120)]
    foes = [e for e in seen if not e.card and e.awake]
    occupied = {cell for u in seen for cell in u.tiles}
    blocked = tuple(sorted(c for e in foes for c in e.tiles))
    result = []
    for q in guards:
        if g.sight(p, q, 10):
            continue
        if not q.can_move or any(h.life.dying and g.sight(q, h, 5) for h in seen if h.card):
            return None
        budget = aid.movement(q, False)
        taken = tuple(sorted(occupied - set(q.tiles)))
        leg = shortest(g.mode, q.pos, q.size, p.pos, 1, 10, blocked, taken, 0, 2 * budget, floor=g.floor)
        if not leg:
            return None
        path, cost, _ = leg
        if not all(g.sight_at(p.pos, 1, a, q.size, 120) for a in path):
            return None
        danger = any(g.sight_at(e.pos, e.size, a, q.size, e.reach) for a in path[:-1] for e in foes)
        if cost > budget * (1 if danger else 2):
            return None
        from .fort_map import cells

        occupied.difference_update(q.tiles)
        occupied.update(cells(path[-1], q.size))
        before = all(order.before(q.i, e.foe) is True for e in hazards if e.loss or e.control or e.contact)
        result.append((q.i, cost, before))
    return tuple(result)


def forecast(g, p, foes, guards, leg):
    order = order_for(g, p, foes, guards)
    danger = hazards(g, p, p, foes, order)
    h = rule.Exit(p.i, g.option(p), p.hp, p.temp, danger)
    spare = [option for q in g.team if q is not p and (option := operator(g, p, q, foes, order))]
    joining = join(g, p, guards, order, danger)
    group = leg is not None and len(leg.escort) == 3
    soon = bool(joining and all(row[2] for row in joining))
    aid_offer = help_return(g, p, foes, order) if not group and not spare else None
    can_hold = g.prepare_spell and p.react and not p.focus and not g.held_spell and not g.book["start"]
    view = rule.Facts(
        4,
        sum(q.awake for q in g.team),
        sum(not q.hp for q in g.team),
        sum(0 < q.hp * 2 <= q.life.maximum for q in g.team),
        bool(danger),
        bool(aid_offer),
        bool(leg),
        group,
        soon and can_hold,
        (h, *spare),
    )
    action = rule.decide(view, g.style)
    if can_hold and joining and not group and (action == "assemble" or action == "wait" and g.proactive):
        action = "ready"
    return view, action, aid_offer, joining
