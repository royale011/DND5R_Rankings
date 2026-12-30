"""Same four slots, one trio per opening, and the same predeclared supplies for the reserve."""

import json
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from . import watch_cycle as cycle
from . import watch_day as day
from . import watch_teams as teams
from .fort_trials import SIGNATURE, load
from .relay_march import depart
from .relay_rescue import Rescue
from .relay_station import resume
from .relay_stock import STOCK
from .station_trials import dispatch


@dataclass(frozen=True)
class Plan:
    supply: str = "ordinary"
    order: str = "cover"
    split: bool = True
    combat: bool = False
    care: str = "prayer"
    terrain: str = "hill"
    flight: str = "expired"


BASE = Plan()
PLANS = {
    "ordinary": BASE,
    "direct": Plan(split=False),
    "assist": Plan(order="assist"),
    "alone": Plan(order="alone"),
    "previous": Plan(order="previous"),
    "treat": Plan(care="treat"),
    "mountain": Plan(terrain="mountain"),
    "refusal": Plan("refuse"),
    "diamond": Plan("gem"),
    "after": Plan("shared"),
    "two": Plan("twoLeft", combat=True),
    "own": Plan("personal", combat=True),
    "party": Plan("squad", combat=True),
    "asked": Plan("shared", combat=True),
    "marked": Plan("marked", combat=True),
    "both": Plan("supplied", combat=True),
}
# Preserve the exact 286-trio run from the prior chapter study. New seeds
# never use the earlier A/B panels or the repeated 26-trio control.
FRESH = (762713, 762721)
SETS = {"earlier": day.BATCHES, "fresh": FRESH}
SUBSETS = {
    "earlier": tuple(PLANS),
    "fresh": ("ordinary", "direct", "assist", "diamond", "after", "asked", "marked", "both"),
}

FIELDS = (
    "trail",
    "trailWindow",
    "atClearDead",
    "atClearStable",
    "atClearDying",
    "sameRound",
    "castAtClear",
    "fightDose",
    "aid",
    "divine",
    "Revivify",
    "Raise Dead",
    "diamond",
    "refused",
    "extraRounds",
    "awake",
    "allWalk",
    "patrolDose",
    "roadDose",
    "roadDeath",
    "roadStable",
    "roadDying",
    "roadSlots",
    "roadPatrolDead",
    "heroDiedRoad",
    "heroUpRoad",
    "noWalker",
    "unattended",
    "unreachable",
    "missingStone",
    "disabled",
    "split",
    "watch",
    "partial",
    "four",
    "continued",
    "handoff",
    "mobilized",
    "careTurns",
    "careSlots",
    "spentDice",
    "prayer",
    "arrive",
    "reach",
    "deployed",
    "wounded",
    "overrun",
    "relieved",
    "noAmmo",
    "escapeCheck",
    "escape",
    "departed",
    "patrolLoss",
    "shot",
    "court",
    "roof",
    "clear",
    "met",
    "joined",
    "force",
    "window",
    "outAll",
    "casualties",
    "healthy",
    "newDeaths",
    "stablePC",
    "dyingPC",
    "fighterDead",
    "slots",
    "dose",
    "stockEnd",
    "atRisk",
    "ran",
    "norUp",
    "norDead",
    "norDying",
    "partialCourt",
    "partialRoof",
    "partialJoined",
    "heroHeld",
    "heroDied",
    "lateAided",
    "newLife",
    "allZero",
    "patrolSaved",
    "handed",
)


def schedule(name):
    for batch in SETS[name]:
        if name == "earlier":
            for seed, seats, groups in day.schedule(batch):
                yield seed, seats, tuple(groups["all"])
        else:
            for j, trio in enumerate(cycle.sequence(batch)):
                if j % 24 == 0:
                    positions = cycle.panels.cycle(teams.POSITIONS, batch, f"rotation/{j}")
                yield batch * 10000 + j, positions[j % 24], trio


def checkpoint(crew, seed, mode, panel, stock=None, trace=False):
    g = Rescue(crew, seed, mode, panel, trace=trace)
    if stock:
        g.equip(stock)
    g.play()
    return g


def first(g, hero):
    r = Counter(
        trail=int(g.finished == "cleared"),
        trailWindow=int(g.finished == "window"),
        heroDiedRoad=int(g.team[hero].life.dead),
        heroUpRoad=int(g.team[hero].awake),
        atClearDead=g.review["deadAtClear"],
        atClearStable=g.review["stableAtClear"],
        atClearDying=g.review["dyingAtClear"],
        allZero=int(not any(t.hp for t in g.team)),
        fightDose=g.review["dose"],
    )
    return r


def settle(g, spec, hero):
    actor = g
    r = first(g, hero)
    if r["trail"]:
        actor = g.branch(STOCK[spec.supply])
        actor.settle_trail()
        for k in (
            "sameRound",
            "castAtClear",
            "fightDose",
            "aid",
            "divine",
            "Revivify",
            "Raise Dead",
            "diamond",
            "refused",
            "extraRounds",
            "patrolDose",
        ):
            r[k] = actor.review[k]
        r["newLife"] = int(r["Revivify"] + r["Raise Dead"] > 0)
        r["allWalk"] = actor.review["allWalk"]
        r["lateAided"] = int(any(a[3] == "Revivify" and a[0] - a[6] >= 8 for a in actor.actions))
    r.update(
        awake=sum(t.awake for t in actor.team),
        roadDeath=sum(t.life.dead for t in actor.team),
        roadStable=sum(t.life.stable for t in actor.team),
        roadDying=sum(t.life.dying for t in actor.team),
        roadPatrolDead=sum(t.life.dead for t in actor.men),
        roadSlots=sum(len(t.used) for t in actor.team),
        roadDose=actor.review["dose"],
        heroDied=int(actor.team[hero].life.dead),
        patrolSaved=sum(q.hp > 0 or q.life.stable for q in actor.men),
    )
    return r, actor


def transfer(r, actor, crew, hero, seed, panel, spec, trace=False):
    r = r.copy()
    f = None
    if r["trail"]:
        move = depart(actor, split=spec.split)
        if move.ready:
            r["heroHeld"] = int(hero not in move.walking)
            counters, f = resume(
                actor,
                crew,
                hero,
                seed,
                panel,
                move,
                order=spec.order,
                terrain=spec.terrain,
                care=spec.care,
                flight=spec.flight,
                trace=trace,
            )
            r.update(counters)
            r["handed"] = r["joined"]
            for metric in ("court", "roof", "joined"):
                r["partial" + metric.capitalize()] = r[metric] * r["partial"]
        else:
            r[move.state] += 1
    if not r["continued"]:
        r["fighterDead"] = r["heroDied"]
        r["casualties"] = r["roadDeath"]
        r["stockEnd"] = STOCK[spec.supply].recovered - STOCK[spec.supply].spent_before - r["roadDose"]
    return r, f


def record(crew, hero, seed, mode, panel, tags):
    fights = {}
    copies = {}
    values = []
    for tag in tags:
        spec = PLANS[tag]
        # Only supplies that can affect a fight need an extra combat run.
        key = spec.supply if spec.combat else None
        if key == "supplied":
            key = "shared"
        if key not in fights:
            fights[key] = checkpoint(crew, seed, mode, panel, STOCK[key] if key else None)
        g = fights[key]
        if spec.supply == "supplied":
            # Keep the same potions used in the ambush. No diamond can
            # affect combat in this series; the first opportunity is after it.
            from copy import copy, deepcopy

            from .relay_stock import Satchels

            g = copy(g)
            prior = deepcopy(g.goods)
            store = Satchels(g.team, STOCK["supplied"])
            store.bottles = prior.bottles
            store.history = prior.history
            store.informed = prior.informed
            store.check()
            g.goods = store
        plan = (spec.supply, spec.combat)
        if plan not in copies:
            copies[plan] = settle(g, spec, hero)
        s, branch = copies[plan]
        r, _ = transfer(s, branch, crew, hero, seed, panel, spec)
        values.append([r[k] for k in FIELDS])
    return values


def one(s, positions, trio, maps, choices, name):
    data = {}
    for m, panel in maps.items():
        rows = []
        for who in teams.OPTIONS:
            crew, hero = teams.arrange(trio, who, choices, s, positions)
            try:
                rows.append(record(crew, hero, s, m, panel, SUBSETS[name]))
            except Exception as ex:
                raise ValueError((s, trio, positions, who, m)) from ex
        data[m] = rows
    return s, positions, trio, data


def work(args):
    name = args[0]
    *paths, out = map(Path, args[1:-2])
    i, n = map(int, args[-2:])
    choices = teams.choices(load(paths, SIGNATURE))
    maps, _ = day.fields()
    jobs = list(schedule(name))
    results = [one(*plan, maps, choices, name) for plan in jobs[i::n]]
    (out / f"{i}.json").write_text(json.dumps(results, separators=(",", ":")), encoding="utf8")


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("relay_trials", sys.argv[1:-1], int(sys.argv[-1]))
