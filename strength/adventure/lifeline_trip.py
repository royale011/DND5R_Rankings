"""Spend on casting. Resolve the reaction, remaining initiative and both sites separately."""

from collections import Counter
from copy import copy
from types import SimpleNamespace

from . import lifeline_map as board
from . import relief_patrol as patrol
from . import secure_day as day
from . import secure_portal as travel
from .chain_catalog import require
from .fort_map import FLOOR
from .relay_rescue import duplicate

WATCH = "Readied Teleport"


def clear_pending(g, why):
    if not g.held_spell:
        return
    p = g.party[g.held_spell[0]]
    if p.focus and p.focus[0] == WATCH:
        g.release(p)
    g.book[why] += 1
    g.held_spell = None


def check_focus(g):
    if g.held_spell:
        p = g.party[g.held_spell[0]]
        if not p.awake or not p.focus or p.focus[0] != WATCH:
            clear_pending(g, "broken")
        elif not p.react:
            clear_pending(g, "reactionLost")


def pay(g, p, hold):
    kind = g.option(p)
    require(p.i == g.owner and kind and p.awake and not p.handled, "not their action")
    p.main = False
    before = p.slots[6]
    if kind == "spell":
        require(g.cast(p, travel.TELEPORT, 7, "hold-exit" if hold else "road-exit") == 7, "unpaid spell")
        g.book["cast"] += 1
    else:
        require(
            g.owner_scroll == p.i and not g.book["scroll"] and not g.counter(p, "read-scroll"),
            "invalid scroll",
        )
        p.handled = True
        g.notify(p, "cast")
        g.owner_scroll = None
        g.book["scroll"] += 1
    require(before - p.slots[6] == int(kind == "spell"), "wrong personal payment")
    g.receipt.setdefault("payments", []).append((p.i, kind, before, p.slots[6], hold))
    if hold:
        require(p.react and not p.focus and not g.held_spell and not g.book["start"], "invalid ready")
        # The turn-start hook expires the spell before actions refresh.
        p.focus = (WATCH, 7, (), g.tick + 2)
        g.held_spell = (p.i, kind, g.tick)
        g.book.update(start=1, heldSlot=int(kind == "spell"), heldScroll=int(kind == "scroll"))
    return kind


def send(g, p, guards, kind, leg=None):
    people = tuple(h for h in g.team if not h.life.dead)
    require(
        p.awake and p in people and len(people) + len(guards) <= 9 and not g.committed_trip, "missing caster"
    )
    require(all(h.awake and h.i in g.yes for h in guards), "unwilling")
    require(board.covered(g, p.pos, (*people, *guards)), "gathering broken")
    g.passengers = tuple(t.i for t in people)
    g.taken_out = tuple(t.i for t in guards)
    g.committed_trip = True
    g.book.update(
        trip=1,
        travellers=len(people),
        dying=sum(t.life.dying for t in people),
        actor=p.i + 1,
        round=g.tick,
        present=sum(1 << (t.i - 4) for t in guards),
        usingSlot=int(kind == "spell"),
        alreadyDead=sum(1 << q.i for q in g.team if q.life.dead),
    )
    g.receipt.update(
        operator=p.i,
        round=g.tick,
        owner=g.owner,
        at=p.pos,
        passengers=[(t.i, t.pos, t.size) for t in (*people, *guards)],
        method=kind,
        walk=leg,
        allies=[t.hp for t in g.team],
    )
    raise travel.Travelled(g)


def release_on_move(g, person):
    if not g.held_spell or person.i not in g.yes or not person.awake:
        return
    check_focus(g)
    if not g.held_spell:
        return
    i, kind, when = g.held_spell
    p = g.party[i]
    if not all(t.awake and t.i in g.yes for t in g.men):
        return
    if not board.covered(g, p.pos, (*g.team, *g.men)):
        return
    require(p.react and g.owner == person.i and when <= g.tick <= when + 1, "invalid reaction")
    p.react = False
    g.release(p)
    g.held_spell = None
    g.book["released"] = 1
    send(g, p, g.men, kind)


def move_and_go(g, p, leg):
    require(leg.cost <= p.move and leg.path[0] == p.pos, "stale gathering plan")
    before = p.move
    phase = p.parity
    if leg.cost:
        g.book["approach"] += 1
        # An unseen obstacle cannot be silently crossed. This check
        # belongs to execution, not to the choice of a destination.
        if any(t in leg.path[1:] for e in g.live() for t in e.tiles):
            g.book["blocked"] += 1
            return
        g.walk(p, leg.route)
    if not g.option(p) or not board.covered(g, p.pos, g.team) or p.pos != leg.path[-1]:
        g.book["blocked"] += 1
        return
    require((before - p.move, p.parity) == (leg.cost, leg.end), "lost movement cost")
    guards = [h for h in g.men if h.i in leg.escort and h.awake and g.sight(p, h, 10)]
    require(len(guards) == len(leg.escort), "changed guard")
    kind = pay(g, p, False)
    send(g, p, guards, kind, [before, phase, leg.path, leg.cost, leg.end])


def arrival(g):
    """An off-turn release starts care AFTER the last guard moved.
    It cannot finish the caster's turn twice or skip an ally's save.
    """
    require(travel.resolve(g.dice.rng, "linked") == ("home", [], 0, 0), "bad destination")
    s = copy(g)
    s.party = s.team = [duplicate(t) for t in g.team]
    s.men = []
    s.logbook = s.book = Counter()
    s.room = SimpleNamespace(guards=[SimpleNamespace(hp=1)])
    s.enemy = {}
    s.force = None
    s.floor = FLOOR
    s.finished = "home"
    s.nonces = g.nonces.copy()
    s.dice = copy(g.dice)
    s.dice.cache = g.dice.cache.copy()
    s.record = g.record.copy()
    s.turns = g.turns.copy()
    s.shouts = g.shouts.copy()
    s.starts = g.starts.copy()
    for i in s.passengers:
        t = s.team[i]
        t.held.clear()
        t.pinned = t.stopped_by = None
        t.pos = travel.ARRIVAL[i]
        if t.focus and t.focus[0] != "Bless":
            t.focus = None
    if s.owner in s.passengers:
        s.turn_end(s.team[s.owner])
    else:
        require(g.book["released"] and s.owner in s.taken_out, "lost initiative")
    # Preserve the whole order. The unplayed suffix must not receive
    # a second turn at the top of the round.
    start = s.queue.index(s.owner)
    for cycle in range(13):
        if cycle:
            s.tick += 1
        lineup = [i for i in (s.queue if cycle else s.queue[start + 1 :]) if i in s.passengers]
        s.unplayed = set(lineup)
        for i in lineup:
            s.unplayed.discard(i)
            p = s.team[i]
            if p.life.dead:
                continue
            s.owner = i
            for q in s.party:
                q.spent = False
            s.turn_start(p)
            if p.life.dying:
                p.life.death_save(s.roll("arrival-save"), s.aura(p))
                g.book["saves"] += 1
            if p.awake:
                p.main = True
                s.aid_allies(p)
            s.turn_end(p)
        if not any(t.life.dying for t in s.team):
            break
    for t in s.team:
        t.check()
    fate = day.observe(s.team, sum(1 << i for i in s.passengers))
    require(not fate.open, "lost arrival")
    g.book.update(
        safe=fate.safe,
        dead=fate.dead,
        slots=sum(len(p.used) for p in s.team),
        afterDeath=fate.dead.bit_count() - g.book["alreadyDead"].bit_count(),
    )


def resolve(g):
    require(g.committed_trip and not g.held_spell, "late arrival")
    arrival(g)
    log = g.book
    team = log["present"]
    left = [t for t in g.men if t.i not in g.taken_out]
    if not left:
        require(team == 7, "incomplete party")
        log["patrol"] = 7
        return log
    # The combat does not stop when PCs depart. Remove only those
    # guards actually transported. Keep the original IDs for the others.
    for t in g.men:
        if t.i in g.taken_out:
            t.active = False
    g.men = left
    g.logbook = Counter()
    g.book = Counter()
    safe, dead, rounds, _, _, stop, *_ = patrol.After.continue_guard(g)

    def restore(bits):
        return sum(1 << (t.i - 4) for j, t in enumerate(left) if bits >> j & 1)

    log.update(
        patrol=team | restore(safe),
        patrolDead=restore(dead),
        laterClear=int(stop == "cleared"),
        laterLimit=int(stop == "window"),
        laterRounds=rounds,
    )
    return log


def finish(g, crew, hero, seed, panel, extra):
    """A readied slot or scroll is absent from every later budget."""
    clear_pending(g, "ended")
    log = g.book
    from . import timely_trials as prior

    _, s = prior.study.settle(g, prior.study.BASE, hero)
    route = prior.study.depart(s) if s.finished == "cleared" else None
    log.update(
        roadClear=int(s.finished == "cleared"),
        patrol=day.observe(s.men, 7 if s.finished == "cleared" else 0).safe,
        patrolDead=day.positions(s.men, lambda q: q.life.dead),
        failedRoad=int(s.finished == "incapacitated"),
    )
    if route and route.ready and log["scroll"]:

        class Spent:
            def attach(self, *args):
                super().attach(*args)
                self.owner_scroll = None

        cls = type(
            "NoSecondScroll",
            (Spent, prior.more.Powers, prior.test.Timing) if extra else (Spent, prior.test.Timing),
            {"tendency": "standard"},
        )
        r = travel.run(s, crew, hero, seed, panel, route, "first", behaviour=cls)
        require(not r["spentScroll"], "same scroll twice")
    else:
        r = prior.transfer(s, crew, hero, seed, panel, route, "standard", extra)
    if r["slot"] or r["spentScroll"]:
        g.receipt["stationPayment"] = [r["actor"] - 1, "spell" if r["slot"] else "scroll"]
    log.update(
        safe=r["safe"],
        dead=r["dead"],
        slots=r["slots"],
        joined=r["joined"],
        station=r["active"],
        laterHome=r["home"],
        laterScroll=r["spentScroll"],
        laterSlot=r["slot"],
    )
    return log
