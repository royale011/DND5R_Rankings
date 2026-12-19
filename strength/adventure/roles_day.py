"""Separate the consequences of the two encounters. Only the actual party goes forward."""

from collections import Counter

from .chain_catalog import require
from .pyarados import COURT, TRAIL
from .relay_profile import key
from .relay_trials import BASE, depart, resume, settle
from .roles_actions import Fort, Road
from .roles_loadout import Member


def names(people, test):
    return frozenset(name for name, p in people.items() if test(p))


def mask(group, universe):
    require(group <= set(universe), "unidentified subjects")
    return sum(1 << j for j, t in enumerate(universe) if t in group)


def patrol(s, f, joined):
    # A passed death save or raising a person twice never adds an ID.
    team = dict(zip(TRAIL, s.men, strict=True))
    total = frozenset(TRAIL)
    positive = names(team, lambda t: t.hp > 0)
    stable = names(team, lambda t: t.life.stable)
    dead = names(team, lambda t: t.life.dead)
    threatened = total - dead
    require(not (positive & stable or (positive | stable) & dead), "inconsistent casualties")
    rescued = stable | positive if s.finished == "cleared" else frozenset()
    unresolved = threatened - rescued
    require(not (rescued & unresolved or rescued & dead), "two outcomes")
    later = {f.patrol[t.i]: t for t in f.escorts} if f else {}
    require(set(later) <= rescued and (not f or len(later) == len(f.escorts)), "no deployment before rescue")
    losses = names(later, lambda t: t.life.dead)
    retired = names(later, lambda t: not t.active)
    require(not losses & retired, "dead escort escaped")
    info = {
        "road": mask(rescued, TRAIL),
        "pending": mask(unresolved, TRAIL),
        "originalDead": mask(dead, TRAIL),
        "stable": mask(stable & rescued, TRAIL),
        "stopped": mask(stable & unresolved, TRAIL),
        "deployed": mask(later.keys(), TRAIL),
        "returned": mask(retired, TRAIL),
        "lost": mask(losses, TRAIL),
        "yard": mask(f.station.withdrawn if f else set(), COURT),
    }
    info.update(
        only=int(bool(rescued) and not joined),
        both=int(bool(rescued) and joined),
        alone=int(not rescued and joined),
    )
    return info


def execute(
    crew, forms, hero, seed, mode, panel, cost, *, trace=False, order="cover", road=Road, station=Fort
):
    g = road(crew, seed, mode, panel, trace=trace)
    for j, (card, form) in enumerate(zip(crew, forms, strict=True)):
        g.party[j] = Member(j, g.party[j].pos, card, cost[key(card)], form)
    g.team = g.party[:4]
    g.play()
    r, s = settle(g, BASE, hero)
    f = None
    if r["trail"]:
        plan = depart(s)
        if plan.ready:
            stats, f = resume(s, crew, hero, seed, panel, plan, order=order, controller=station, trace=trace)
            r.update(stats)
    people = f.party[:4] if f else s.team
    for p in people:
        p.check()
    trail = patrol(s, f, r["joined"])
    require(trail["lost"].bit_count() == r["patrolLoss"], "different final loss")
    details = Counter()
    for site, game in (("pass", s), ("fort", f)):
        if not game:
            continue
        for k, v in game.record.items():
            if isinstance(k, tuple) and k[0] == "power" and k[1] == hero:
                details[site + "/" + k[2]] += v
    for token, refund in people[hero].refunds:
        details["rest/" + token] += refund
    result = dict(trail)
    result.update(
        {
            name: r[name]
            for name in ("trail", "continued", "court", "roof", "joined", "trailWindow", "window", "prayer")
        }
    )
    result.update(
        dead=sum(int(p.life.dead) << p.i for p in people),
        dying=sum(int(p.life.dying) << p.i for p in people),
        up=sum(int(p.awake) << p.i for p in people),
        liveHero=int(bool(people[hero].hp or people[hero].life.stable)),
        deadHero=int(people[hero].life.dead),
        early=int(people[hero].i in s.fallen and not s.team[hero].life.dead),
        slots=sum(len(p.used) for p in people),
        ownSlots=len(people[hero].used),
        legacy=r["patrolSaved"],
    )
    require(
        result["trail"] >= result["continued"] >= result["court"] >= result["roof"] >= result["joined"],
        "broken sequence",
    )
    require(
        result["legacy"]
        == result["road"].bit_count()
        + result["stopped"].bit_count()
        + (0 if r["trail"] else sum(p.hp > 0 for p in s.men)),
        "unexplained head count",
    )
    return result, details, s, f
