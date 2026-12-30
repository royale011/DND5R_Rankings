"""Replay the same Mercy hand, separating occupied actions, later falls and stops in danger."""

import json
import sys
from pathlib import Path

from . import roles_trials as trial
from .chain_catalog import require
from .roles_actions import Fort, Road
from .roles_day import execute
from .roles_loadout import uses
from .station_trials import dispatch

SUB = ("Monk/Warrior of Mercy/XPHB", "subclass", "")
FRESH = (892109, 892121, 892129, 892147, 892153, 892163)
PLANS = ("ordinary", "without", "harm", "heal", "full", "lift", "flurry", "steady")


class Observe:
    def heal(self, p, q, amount, name):
        pc = hasattr(q, "i") and type(q.i) == int and q.i < 4
        down = pc and not q.hp
        super().heal(p, q, amount, name)
        if down and q.hp:
            self.record["wake", q.i] += 1
            q.recent_hands = name == "hands"
            if name == "hands":
                self.record["rescued", q.i] += 1
                q.offered = False
                q.executed = False
                self.record["atFort" if hasattr(self, "escorts") else "onRoad", q.i] += 1
                self.record["oneRecipient", q.i] = 1

    def turn_start(self, p):
        super().turn_start(p)
        if p.awake and getattr(p, "recent_hands", False) and not p.offered:
            self.record["couldAct", p.i] += 1
            p.offered = True
            self.record["readyAfter" if self.finished == "cleared" else "readyDuring", p.i] += 1

    def committed_action(self, p):
        if self.owner == p.i and getattr(p, "recent_hands", False) and not p.executed:
            require(p.offered, "unowned intervention")
            self.record["acted", p.i] += 1
            self.record["aidAct" if self.finished == "cleared" else "combatAct", p.i] += 1
            p.executed = True

    def attack(self, p, *args, **kwargs):
        self.committed_action(p)
        return super().attack(p, *args, **kwargs)

    def cast(self, p, *args, **kwargs):
        value = super().cast(p, *args, **kwargs)
        if value:
            self.committed_action(p)
        return value

    def damage(self, p, *args, **kw):
        before = p.hp
        n = super().damage(p, *args, **kw)
        if before and not p.hp and type(p.i) == int and p.i < 4:
            self.record["downs", p.i] += 1
            if getattr(p, "recent_hands", False):
                if not p.offered:
                    self.record["beforeTurn", p.i] += 1
                if p.executed:
                    self.record["afterAction", p.i] += 1
                p.recent_hands = False
                self.record["downAgain", p.i] += 1
        return n

    def aid_one(self, p, q, *, commander=False):
        if self.variant == "heal" and uses(p, "Mercy") and not commander and q.hp:
            return False
        if self.variant == "harm" and uses(p, "Mercy"):
            # Temporarily withhold the healing option, leaving the ordinary
            # first-aid or spell options and all their costs available.
            p.form = ""
            try:
                return super().aid_one(p, q, commander=commander)
            finally:
                p.form = "Mercy"
        if (
            self.variant in ("flurry", "steady")
            and uses(p, "Mercy")
            and p.awake
            and p.main
            and p.bonus
            and p.stock["focus"]
            and not commander
            and self.sight(p, q, 5)
            and self.live()
        ):
            # Spend the BA and one point on the entire flurry. Replace
            # exactly one strike, the L3 version. No free Hand of Harm.
            if self.variant == "steady" and self.reconsider(p, q):
                return False
            p.debit("focus")
            p.bonus = False
            self.event(p, "flurryAid", q)
            self.heal(p, q, self.roll("hands", 10) + p.card.stats[4], "hands")
            self.lift(q)
            for j in (1, 2):
                target = next((e for e in self.order_targets(p) if self.dist(p, e) <= 5), None)
                if not target:
                    break
                self.weapon(p, target, p.card.close, f"flurry/{j}")
                self.record["followUp"] += 1
            return True
        return super().aid_one(p, q, commander=commander)

    def reconsider(self, p, q):
        # A stable unconscious ally who has already acted, still in
        # enemy reach, can wait. Never withhold help just because of
        # the next die, unseen initiative, death saves or score.
        if not q.life.stable or q.i in self.unplayed:
            return False
        exposed = any(t.awake and self.sight(p, t) and self.sight(t, q, t.reach) for t in self.live())
        self.record["deferred"] += int(exposed)
        return exposed

    def aid_allies(self, p):
        if self.variant == "harm" and uses(p, "Mercy"):
            p.form = ""
            try:
                return super().aid_allies(p)
            finally:
                p.form = "Mercy"
        return super().aid_allies(p)

    def lift(self, q):
        if self.variant != "heal":
            super().lift(q)

    def on_hit(self, p, *a, **kw):
        if self.variant in ("heal", "lift") and uses(p, "Mercy"):
            return 0
        return super().on_hit(p, *a, **kw)


def controllers(name):
    require(name in PLANS, "unknown treatment")
    return (
        type("Pass", (Observe, Road), {"variant": name}),
        type("Siege", (Observe, Fort), {"variant": name}),
    )


def plans():
    yield from trial.independent()
    for b in FRESH:
        for j, trio in enumerate(trial.trials.cycle.sequence(b)):
            if j % 24 == 0:
                order = trial.trials.cycle.panels.cycle(trial.trials.teams.POSITIONS, b, f"mercy/{j}")
            yield b * 10000 + j, order[j % 24], trio


NAMES = (
    "road",
    "continued",
    "joined",
    "lost",
    "me",
    "other",
    "fallenBefore",
    "fallenAfter",
    "everDeadOnRoad",
    "stableAtFort",
    "heroOpen",
    "pending",
    "stableRisk",
    "down",
    "woke",
    "hand",
    "again",
    "repeatDied",
    "notCleared",
    "wait",
    "extraHits",
    "slots",
    "endangered",
    "lookedAfter",
    "healing",
    "release",
    "harm",
    "focusLeft",
    "aidBA",
    "recipients",
    "couldAct",
    "acted",
    "beforeTurn",
    "afterAction",
    "onRoad",
    "atFort",
    "readyAfter",
    "readyDuring",
    "aidAct",
    "combatAct",
)


def sample(team, hero, seed, panel, mode, cost, name, pair):
    forms = [""] * 4
    if name not in ("without", "ordinary"):
        forms[hero] = "Mercy"
    r, v, g, f = execute(team, forms, hero, seed, mode, panel, cost, road=pair[0], station=pair[1])
    total = g.record.copy()
    if f:
        total.update(f.record)
    people = f.party[:4] if f else g.team
    seat = [p for p in people if p.i != hero]

    def mask(people, fn):
        return sum(1 << p.i for p in people if p.i != hero and fn(p))

    prior = mask(g.team, lambda q: q.life.dead)
    dead = mask(seat, lambda q: q.life.dead)
    require(not prior & ~dead, "unrecorded post-road resurrection")

    def times(k):
        return sum(total[k, p.i] for p in seat)

    def count(k):
        return v["pass/" + k] + v["fort/" + k]

    again = mask(seat, lambda q: total["downAgain", q.i])
    threat = bool(not r["trail"] or f and f.station.active)
    at_risk = mask(seat, lambda q: q.active and q.life.stable and threat)
    owner = people[hero]
    data = (
        r["road"],
        r["continued"],
        r["joined"],
        r["lost"],
        r["deadHero"],
        dead,
        prior,
        dead & ~prior,
        mask(seat, lambda q: q.i in g.fallen),
        at_risk if f else 0,
        int(owner.life.dying or (owner.active and owner.life.stable and threat)),
        r["dying"] & ~(1 << hero),
        at_risk,
        times("downs"),
        times("wake"),
        times("rescued"),
        times("downAgain"),
        again & dead,
        1 - r["trail"],
        total["deferred"],
        total["followUp"],
        r["slots"],
        mask(g.team, lambda q: bool(not r["trail"] and q.life.stable)),
        mask(g.team, lambda q: bool(r["trail"] and q.life.stable)),
        count("mercyHeal") + count("flurryAid"),
        count("mercyLift"),
        count("harm"),
        people[hero].stock["focus"],
        count("flurryAid"),
        sum(bool(total["oneRecipient", q.i]) for q in seat),
        times("couldAct"),
        times("acted"),
        times("beforeTurn"),
        times("afterAction"),
        times("onRoad"),
        times("atFort"),
        times("readyAfter"),
        times("readyDuring"),
        times("aidAct"),
        times("combatAct"),
    )
    require(len(data) == len(NAMES), "missing receipt")
    return data


def work(args):
    *folders, health, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    cards = trial.trials.load(folders, trial.trials.SIGNATURE)
    options = trial.trials.teams.choices(cards)
    costs = trial.profile.catalogue(health, cards)
    choices = dict(trial.pick(cards, "compare"))[SUB]
    maps, _ = trial.trials.day.fields()
    variants = {name: controllers(name) for name in PLANS}
    result = []
    for seed, seats, trio in list(plans())[i::n]:
        hero = seats.index(0)
        stream = trial.Stream(seed)
        team = tuple(stream.hand(choices if not z else options[trio[z - 1]], j) for j, z in enumerate(seats))
        reserve = list(team)
        reserve[hero] = stream.hand(options["Ref"], hero)
        try:
            result.append(
                [
                    seed,
                    {
                        m: {
                            name: sample(
                                tuple(reserve) if name == "ordinary" else team,
                                hero,
                                seed,
                                panel,
                                m,
                                costs,
                                name,
                                pair,
                            )
                            for name, pair in variants.items()
                        }
                        for m, panel in maps.items()
                    },
                ]
            )
        except Exception as ex:
            raise ValueError((seed, seats, trio)) from ex
    (out / f"{i}.json").write_text(json.dumps(result), encoding="utf8")


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("roles_rescue", sys.argv[1:-1], int(sys.argv[-1]))
