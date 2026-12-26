"""Level 13. Scope each adaptation to one replay in an isolated worker.

The baseline keeps the signed encounter code. The other arms pay interrupted
prefixes before comparing ties and equally priced near-target alternatives.
"""

from collections import Counter
from contextlib import ExitStack, contextmanager
from itertools import pairwise
from unittest.mock import patch

from . import grid_policy, lane_area
from .chain_catalog import require
from .choice_battle import Clash
from .cordon_grants import roll
from .fort_attack import Attacks
from .fort_encounter import Encounter
from .fort_field import Field
from .fort_hostiles import Hostiles
from .fort_map import DEBRIS, ROCKS, between, cells, neighbours, travel
from .fort_units import DANCER
from .watch_trail import Ambush

ARMS = ("old", "debit", "assist", "neutral", "space", "gaze", "snare", "area")


def plans(day):
    require(day in ("station", "colossus"), "missing level 13 site")
    return (
        ARMS if day == "colossus" else tuple(k for k in ARMS if k not in ("assist", "gaze", "snare", "area"))
    )


AUDIT, APPROACH, TURN_END = Field.audit, Field.route, Encounter.turn_end


def zone(game):
    if isinstance(game, Ambush):
        return "trail"
    if isinstance(game, Clash):
        return game.site
    return "fort"


def pick(seed, scope, game, actor, options, stats):
    """Repeated inquiries about the same tie return the same answer this turn."""
    if not options:
        return None
    top = max(rank for rank, _ in options)
    peers = sorted((q for rank, q in options if rank == top), key=lambda q: q.i)
    if len(peers) == 1:
        return peers[0]
    key = zone(game)
    stats[key + "Ties"] += 1
    ids = [t.i for t in peers]
    require(len(ids) == len(set(ids)), "duplicate candidate")
    index = roll(seed, len(ids), "lane-target", key, game.tick - game.start, game.owner, actor.i, scope, ids)
    return peers[index - 1]


def targets(seed, stats, site, assist=False):
    def select(g, p, reach=500, focus=None, *, spell=False):
        trail, giant = site == "trail", site == "giant"
        party = (g.team if any(h.hp for h in g.team) else g.men) if trail else g.party
        options = []
        for q in party:
            if not q.hp or not g.sight(p, q, reach) or (spell and q.i in g.assigned):
                continue
            d = g.dist(p, q)
            near = d <= (p.reach if giant else 5)
            # Same evidence as the three original encounters. Omit only
            # absolute coordinates and order of insertion.
            rank = g.sign[p.i].rank(
                q.i,
                g.tick,
                focus=q == focus,
                gripped=site == "fort" and bool(q.pinned) and not spell,
                near=near,
                clear=spell or not g.cover(p, q),
                immediate=not trail and near and q.awake and not spell,
                distance=d,
                policy="consequence" if trail else g.rule.threat,
            )[:-1]
            if trail:
                rigid = bool(q.stun and q.stun[0] == "dance") and not spell
                rank = (rigid and near, rigid, rank)
            if giant:
                pack = any(u is not p and u.awake and g.dist(u, q) <= 5 for u in g.live())
                rank = (rank, pack)
            options.append((rank, q))
        if assist and options:
            # Same priority of threat and reach, same geometrical tie breaker.
            # Put Pack Tactics before an otherwise arbitrary coordinate.
            victim = max(options, key=lambda item: (item[0], item[1].pos, -item[1].i))[1]
            baseline = max(options, key=lambda item: (item[0][0], item[1].pos, item[0][1], -item[1].i))[1]
            if victim is not baseline:
                stats["packFirst"] += 1
            return victim
        return pick(seed, "spell" if spell else "attack", g, p, options, stats)

    return select


def charge(g, actor, points, phase, difficult):
    """Actual price of an entered prefix. Rough ground never stacks with a body."""
    feet, end = travel(g.mode, points, actor.size, phase, floor=g.floor)
    for a, b in pairwise(points):
        entered = set(cells(b, actor.size)) - set(cells(a, actor.size))
        if not difficult.isdisjoint(entered) and (DEBRIS | ROCKS).isdisjoint(entered):
            feet += 5
    return feet, end


def occupants(g, p):
    return [h for h in g.present() if h is not p and not set(h.tiles).isdisjoint(p.tiles)]


def share(g, p):
    """Only the exact pairs and tiles proven by involuntary interruption may overlap."""
    if p.life.dead:
        return
    for h in occupants(g, p):
        for point in set(p.tiles) & set(h.tiles):
            g.__dict__.setdefault("_stops", set()).add((frozenset((p.i, h.i)), point))


def audit(g):
    # Keep the ordinary wall, overlap and card checks everywhere else.
    if not getattr(g, "_stops", None):
        return AUDIT(g)
    present = g.present()
    still = set()
    for i, p in enumerate(present):
        require(set(p.tiles) <= g.floor, "wall")
        p.check()
        for h in present[:i]:
            for pt in set(p.tiles) & set(h.tiles):
                still.add((frozenset((p.i, h.i)), pt))
    require(still <= g._stops, "voluntary overlap")
    g._stops = still


def finish(stats):
    def end(g, p):
        TURN_END(g, p)
        if (
            not p.life.dead
            and p.active
            and p.vanish is None
            and any(h.size >= p.size for h in occupants(g, p))
        ):
            p.life.prone = True
            stats["sharedEnd"] += 1

    return end


def walking(stats):
    def walk(g, p, path, *, safe=False):
        if not path or not p.can_move or p.move <= 0:
            return False
        route = path[0]
        require(route[0] == p.pos, "walk from a stale position")
        if p.life.prone:
            if not p.pace or p.move < p.pace // 2 or len(route) == 1:
                return False
            p.move -= p.pace // 2
            p.life.prone = False
            stats["stood"] += 1
        budget, phase = p.move, p.parity
        rough = {t for h in g.present() if not h.awake and bool(h.card) != bool(p.card) for t in h.tiles}
        taken = {c for h in g.present() if h is not p for c in h.tiles} | set(g.civilians)
        priced = []
        total = last = 0
        carry = phase
        for a, b in pairwise(route):
            cost, carry = charge(g, p, (a, b), carry, rough)
            total += cost
            if total > budget:
                break
            priced.append((cost, carry))
            if taken.isdisjoint(cells(b, p.size)):
                last = len(priced)
        if not last:
            return False
        attackers = g.live() if p.card else g.party
        reached = 0
        interrupted = False
        for n, (cost, carry) in enumerate(priced[:last], 1):
            if not safe:
                for u in attackers:
                    if not u.awake or not u.react:
                        continue
                    if g.dist(u, p) <= u.reach < between(g.mode, u.pos, u.size, route[n], p.size) and g.sight(
                        u, p
                    ):
                        g.opportunity(u, p)
                        if not p.can_move:
                            break
            if not p.can_move:
                interrupted = True
                break
            p.pos = route[n]
            p.parity = carry
            p.move -= cost
            reached = n
            prone = p.life.prone
            g.entry_effects(p, n, route[n - 1])
            if p.life.prone and not prone and p.can_move:
                stats["fallen"] += 1
            if not p.can_move or (p.life.prone and not prone):
                # Stop on a newly triggered fall. No free extra steps while prone.
                interrupted = True
                break
        paid, end = charge(g, p, route[: reached + 1], phase, rough)
        grid_policy.consistent(0 <= p.move == budget - paid and p.parity == end, "different walk price")
        if interrupted:
            if reached:
                stats["cutShort"] += 1
                stats["partialFeet"] += paid
            if occupants(g, p):
                stats["sharedStop"] += 1
                share(g, p)
        if reached:
            stats["walks"] += 1
            stats["feet"] += paid
            g.note("walk", p.i, route[0], p.pos, paid)
        return reached > 0 and not interrupted

    return walk


def risk(g, p, via, to, foes):
    leave = near = 0
    for e in foes:
        contact = between(g.mode, to, p.size, e.pos, e.size) <= e.reach
        near += contact
        if (
            not contact
            and between(g.mode, via, p.size, e.pos, e.size) <= e.reach
            and g.sight_at(e.pos, e.size, via, p.size, e.reach)
        ):
            leave += 1
    return leave, near


def reserve(g, p, target, taken, ban):
    """Count adjacent allies for whom a square is the sole free next melee landing.
    No knowledge of allies' future choices, initiative, dice or hidden snares.
    """
    demand = Counter()
    for h in g.party:
        if h is p or h.i >= 4 or not h.awake or not h.can_move or h.size != 1 or not g.sight(p, h, 10):
            continue
        if g.dist(h, target) <= 5 or not g.sight(h, target, 10):
            continue
        candidates = [
            spot
            for spot, _, _, swept in neighbours(h.pos, 1, g.floor)
            if spot not in taken
            and ban.isdisjoint(swept)
            and between(g.mode, spot, 1, target.pos, target.size) <= 5
        ]
        if len(candidates) == 1:
            demand[candidates[0]] += 1
    return demand


def positioning(seed, stats):
    def plan(g, p, q, reach, avoid=False):
        original = APPROACH(g, p, q, reach, avoid)
        if (
            not original
            or not p.card
            or p.i >= 4
            or p.size != 1
            or not p.awake
            or not p.can_move
            or q.card
            or not g.sight(p, q)
        ):
            return original
        path, _, _ = original
        if len(path) < 2:
            return original
        via, end = path[-2:]
        troops = g.present()
        rough = {c for t in troops if not t.awake and not t.card for c in t.tiles}
        budget, carry = charge(g, p, path, p.parity, rough)
        if budget > p.move:
            return original
        taken = {c for t in troops if t is not p for c in t.tiles} | set(g.civilians)
        ban = {c for t in troops if not t.card and (t.awake or t.i == g.force) for c in t.tiles}
        seen = [e for e in g.live() if e.awake and g.sight(p, e)]
        danger = set(getattr(g, "risk_tiles", set()))
        known = getattr(g, "found", set())
        options = {}
        for spot, _, _, swept in neighbours(via, 1, g.floor):
            if spot in taken or spot in path[:-1] or not ban.isdisjoint(swept):
                continue
            if spot in danger or any(between(g.mode, spot, 1, t, 1) <= 10 for t in known):
                continue
            if between(g.mode, spot, 1, q.pos, q.size) != between(g.mode, end, 1, q.pos, q.size):
                continue
            if not g.sight_at(spot, 1, q.pos, q.size, reach):
                continue
            if charge(g, p, (*path[:-1], spot), p.parity, rough) != (budget, carry):
                continue
            options[spot] = risk(g, p, via, spot, seen)
        if end not in options or len(options) < 2:
            return original
        demand = reserve(g, p, q, taken, ban)
        ranks = {s: (v[0], demand[s], v[1]) for s, v in options.items()}
        best = min(ranks.values())
        if best >= ranks[end]:
            return original
        peers = sorted(k for k, v in ranks.items() if v == best)
        draw = roll(seed, len(peers), "lane-route", zone(g), g.tick - g.start, p.i, q.i, via)
        out = peers[draw - 1]
        stats["reroutes"] += 1
        stats["lessRisk"] += int(best[0] < ranks[end][0])
        stats["space"] += int(best[1] < ranks[end][1])
        return (*path[:-1], out), budget, carry

    return plan


@contextmanager
def policy(arm, seed, stats):
    require(arm in ARMS, "unknown comparison")
    with ExitStack() as stack:

        def response(method, cls):
            def event(g, p, q):
                if cls is Clash and p.card:
                    return method(g, p, q)
                if cls is Ambush and p.i != DANCER and not (p.card and p.i >= 4):
                    return method(g, p, q)
                require(p.awake and p.react and g.sight(p, q) and g.dist(p, q) <= p.reach, "invalid reaction")
                stats[("incoming" if q.i < 4 else "atMilitia") if q.card else "outgoing"] += 1
                down = q.can_move
                v = method(g, p, q)
                require(not p.react, "unpaid reaction")
                stats["blocked"] += int(down and not q.can_move)
                return v

            return event

        for cls in (Attacks, Clash, Ambush):
            stack.enter_context(patch.object(cls, "opportunity", response(cls.opportunity, cls)))
        if arm != "old":
            stack.enter_context(patch.object(Field, "audit", audit))
            stack.enter_context(patch.object(Encounter, "turn_end", finish(stats)))
            stack.enter_context(patch.object(Field, "walk", walking(stats)))
        if arm == "assist":
            stack.enter_context(patch.object(Clash, "select", targets(seed, stats, "giant", True)))
        if arm in ("neutral", "space", "gaze", "snare", "area"):
            for cls, method, site in (
                (Ambush, "target", "trail"),
                (Hostiles, "target", "fort"),
                (Clash, "select", "giant"),
            ):
                stack.enter_context(patch.object(cls, method, targets(seed, stats, site)))
        if arm in ("gaze", "snare", "area"):
            stack.enter_context(patch.object(Clash, "enemy_turn", lane_area.control(seed, stats, arm)))
        if arm in ("space", "gaze", "snare", "area"):
            stack.enter_context(patch.object(Field, "route", positioning(seed, stats)))
        yield
