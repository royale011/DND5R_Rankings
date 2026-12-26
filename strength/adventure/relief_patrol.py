"""Replay the guard detail after the PCs leave. Offer one voluntary rendezvous separately."""

import json
import sys
from pathlib import Path

from . import relief_road as road
from .chain_catalog import require
from .station_trials import dispatch
from .validation import digest

EXTRA = ("signal", "moves", "feet", "dash", "disengage", "interrupted")
CONTINUE = ("standard", "last", "first", "reserve")
FIELDS = ("safe", "dead", "rounds", "guards", "foes", "end", "initial", "opposition", "attacks", "ongoing")


def install(cls, crew, forms, seed, mode, panel, cost, tag):
    g = cls(crew, seed, mode, panel)
    for i, card in enumerate(crew):
        g.party[i] = road.Member(i, g.party[i].pos, card, cost[road.trials.base.profile.key(card)], forms[i])
    g.team = g.party[:4]
    g.prepare(tag)
    return g


class After(road.FirstLeg):
    def attack(self, p, q, *a, **kw):
        if self.departed:
            require(p.i not in range(4) and q.i not in range(4), "attacked through teleport")
            self.exchanges += 1
        return super().attack(p, q, *a, **kw)

    departed = False
    exchanges = 0

    def continue_guard(self):
        # The agreement for the original party does not bind anyone met
        # on the way. No automatic two-round deaths after intervention.
        require(self.committed_trip and not self.finished and not self.logbook["militia"], "wrong checkpoint")
        actor = self.owner
        start = self.tick
        initial = road.day.positions(self.men, lambda p: p.awake)
        left = sum(e.hp for e in self.live())
        away = self.team
        self.departed = True
        # No remote turns for vanished PCs. Drop battlefield concentration
        # on departure as on arrival. Leave existing short buffs on their clocks.
        ongoing = sum(int(bool(p.focus)) for p in away)
        for p in away:
            p.active = False
            p.held.clear()
            p.stopped_by = p.pinned = None
        for p in away:
            if p.focus and p.focus[0] != "Bless":
                self.release(p)
        self.team = []
        self.witnesses = {}
        self.logbook.clear()
        self.owner = actor
        a = b = 0
        end = "window"
        for step in range(start, 61):
            if step == start:
                queue = self.queue[self.queue.index(actor) + 1 :]
            else:
                self.tick = step
                self.assigned.clear()
                self.unplayed = set(range(4, 7))
                queue = self.queue
            for i in queue:
                if i in range(4):
                    # A duration tied to a departed creature's next turn
                    # still expires. No additional attack or reaction.
                    p = away[i]
                    if p.focus and self.tick >= p.focus[3]:
                        self.release(p)
                    for t in self.enemy.values():
                        if t.grant == i:
                            t.grant = None
                        if t.stun and t.stun[:2] == ("ki", i):
                            t.stun = None
                        if t.slow == i:
                            t.slow = None
                        if t.chill == i:
                            t.chill = None
                    continue
                if i in self.enemy and not self.enemy[i].hp:
                    continue
                if not any(t.hp or t.life.dying for t in self.men):
                    break
                self.round_turn(i)
                a += int(i in (4, 5, 6))
                b += int(i in self.enemy)
                if not any(t.active and t.hp for t in self.enemy.values()) and not any(
                    t.life.dying for t in self.men
                ):
                    break
            self.audit()
            if not any(t.active and t.hp for t in self.enemy.values()) and not any(
                t.life.dying for t in self.men
            ):
                end = "cleared"
                break
            if not any(t.hp or t.life.dying for t in self.men):
                end = "fallen"
                break
        after = road.day.observe(self.men, (1 << len(self.men)) - 1 if end == "cleared" else 0)
        return [after.safe, after.dead, self.tick - start, a, b, end, initial, left, self.exchanges, ongoing]


class Call(road.FirstLeg):
    signal = None

    def gather(self, p):
        before = self.logbook["seen"]
        super().gather(p)
        if (
            self.signal is None
            and self.logbook["seen"] > before
            and p.awake
            and not p.silenced
            and all(h.awake and self.sight(p, h, 60) for h in self.men)
        ):
            # Explicitly willing control, shared language, short audible
            # call at 60 feet or less. No free persuasion or movement.
            self.signal = p.i
            self.logbook["signal"] = self.tick

    def player_turn(self, p):
        if self.signal is None or p.i < 4 or not p.awake or not p.can_move or not p.move:
            return super().player_turn(p)
        leader = self.party[self.signal]
        if not leader.awake or not self.sight(p, leader, 120) or self.sight(p, leader, 10):
            return super().player_turn(p)
        if any(t.life.dying and self.sight(p, t, 5) for t in self.party):
            return super().player_turn(p)
        route = self.route(p, leader, 10)
        if not route:
            return super().player_turn(p)
        # Disengage when crossing a visible threat, otherwise Dash if
        # needed. Both consume the attack action. No borrowing tomorrow's turn.
        seen = [e for e in self.live() if e.awake and self.sight(p, e, 120)]
        danger = any(
            any(self.sight_at(e.pos, e.size, at, p.size, e.reach) for at in route[0][:-1]) for e in seen
        )
        rush = not danger and route[1] > p.move
        if rush:
            p.move += p.pace
        before = p.move
        self.walk(p, route, safe=danger)
        self.logbook.update(
            moves=1, feet=before - p.move, dash=int(rush), disengage=int(danger), interrupted=int(not p.awake)
        )
        if not (rush or danger) and p.awake:
            return super().player_turn(p)


def summon(crew, forms, seed, hero, mode, panel, cost):
    game = install(Call, crew, forms, seed, mode, panel, cost, "together")
    try:
        game.play()
    except road.source.Travelled:
        book = game.home()
        return [book[k] for k in (*road.FIELDS, *EXTRA)], game.proof
    return finish_road(game, crew, seed, hero, panel)


def finish_road(game, crew, seed, hero, panel):
    book = game.logbook
    _, end = road.trials.study.settle(game, road.trials.study.BASE, hero)
    route = road.trials.study.depart(end) if end.finished == "cleared" else None
    after = road.trials.transfer(end, crew, hero, seed, panel, route, "standard", False)
    book.update(
        stayed=int(end.finished == "cleared"),
        militia=road.day.observe(end.men, 7 if end.finished == "cleared" else 0).safe,
        militiaDead=road.day.positions(end.men, lambda q: q.life.dead),
        awake=sum(t.awake for t in end.team),
        stable=sum(t.life.stable for t in end.team),
        allDown=int(end.finished == "incapacitated"),
        dispatch=after["active"],
    )
    for k in ("safe", "dead", "joined", "slots", "home", "slot", "spentScroll"):
        book[k] = after[k]
    return [book[k] for k in (*road.FIELDS, *EXTRA)], None


def compare(case, rec, jobs, options, panels, cost):
    seed, seats, trio = case
    hero = seats.index(0)
    require([seed, hero] == rec[:2], "roster changed")
    rng = road.trials.base.Stream(seed)
    crew = [rng.hand(options[trio[k - 1]], i) if k else None for i, k in enumerate(seats)]
    forms = [""] * 4
    rows = []
    for key, hands in jobs:
        name = key[0]
        card = crew[hero] = rng.hand(hands, hero)
        forms[hero] = road.trials.choose(name, card)
        for who, m, outcomes, prefixes in rec[2]:
            if who != name:
                continue
            panel = panels[m]
            follow = {}
            for method in CONTINUE:
                if method not in prefixes:
                    continue
                g = install(After, tuple(crew), forms, seed, m, panel, cost, method)
                try:
                    g.play()
                except road.source.Travelled:
                    require(digest(g.proof) == digest(prefixes[method]), "different rescue")
                    follow[method] = g.continue_guard()
                else:
                    raise ValueError("missing trip")
            earlier = outcomes[road.PLANS.index("together")]
            touched = earlier[road.FIELDS.index("seen")]
            if touched or seed % 10000 in (0, 79):
                r, p = summon(tuple(crew), forms, seed, hero, m, panel, cost)
                if not r[len(road.FIELDS)]:
                    require(r[: len(earlier)] == earlier, "move before call")
            else:
                r, p = earlier + [0] * len(EXTRA), None
            rows.append([name, m, follow, r, p])
    return seed, rows


def work(args):
    *folders, health, records, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    inputs = road.trials.load(folders, health, "old")
    cases = sorted(road.trials.cases("old") + road.trials.cases("new"))
    batch = []
    for c in cases[i::n]:
        rec = json.loads((records / f"{c[0]}.done").read_bytes())
        r = compare(c, rec, *inputs)
        batch.append(r)
        (out / f"{c[0]}.done").write_text(json.dumps(r, separators=(",", ":")))
    (out / f"{i}.json").write_text(json.dumps(batch, separators=(",", ":")))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("relief_patrol", sys.argv[1:-1], int(sys.argv[-1]))
