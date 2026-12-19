"""Matched tests of a plan, a visible signal and a paid intervention.
All choices are frozen on the near side of the first attempt.
"""

import json
import sys
from copy import deepcopy
from math import ceil
from pathlib import Path

from .chain_catalog import require
from .choice_giant import finish
from .rally_handoff import Rescue, checked, stamp
from .rally_knowledge import ETA, Brief, Secrets, describe, partner, plan
from .reclaim_duty import KEYS, dispatch_team
from .reclaim_trials import choice_probe, people, replay
from .station_trials import dispatch

HABITS = ("common", "familiar", "rehearsed")
# Only the last two panels buy the diamond. Normal availability is not
# inferred from a character's remaining starting gold.
SUPPLIES = ("restDivine", "stone", "restStone")
ARMS = (
    "together",
    "solo",
    "pair",
    "signal",
    "late",
    "common",
    "ordinary",
    "rehearsed",
    "inspect",
    "friend",
    "oneSecret",
    "twoSecrets",
    "surprised",
    "bold",
    "cautious",
    "unconfirmed",
    "independent",
    "warnPair",
)
EVENTS = (
    "posted",
    "passedAlly",
    "steppedAside",
    "noSplit",
    "tied",
    "slipped",
    "missedClimb",
    "blocked",
    "slow",
    "turned",
    "arrived",
    "sawDown",
    "couldAct",
    "down",
    "rescued",
    "actedAfter",
    "paidAid",
    "buddyLost",
    "leadLost",
    "buddySafe",
    "leadSafe",
    "hindered",
    "boons",
    "heroSpend",
    "known",
    "inspect",
    "hollow",
    "shared",
    "consent",
    "preparation",
    "shifted",
    "earlyEnemy",
    "present",
    "cover",
    "fit",
    "attempt",
    "beforeMove",
    "ownAid",
    "heroAid",
    "firstLift",
    "sawStanding",
    "foundDead",
    "downBefore",
    "postDeath",
    "postSafe",
    "fallback",
    "unseen",
    "separate",
)
TAGS = ("together", "solo", "pair", "signal")
# The old travel ledger's "arrived" counts a portal transfer. Preserve
# its numeric position but distinguish it from a helper's arrival turn.
TRAVEL = tuple("portal" if label == "arrived" else label for label in KEYS)
FIELDS = (*TRAVEL, *EVENTS, "action", "leader", "helper", "eta")
require(len(FIELDS) == len(set(FIELDS)), "duplicate event label")


def basecases(sample):
    if sample == "six":
        return people.cases("all") + people.cases("fresh")
    if sample == "four":
        return choice_probe.cases()
    require(sample == "pilot", "bad series")
    return people.cases("check")


def inspect(game, active):
    """One declared inspection with a trained helper if available.
    No learned outcome on a miss, no automatic passive wall scan.
    """
    actors = {p.i: p.h.entry.seat.actor["Perception"] for p in active}
    i = max(actors, key=lambda seat: (actors[seat].modifier, actors[seat].floor, -seat))
    test = actors[i]
    trained = any(c.trained for j, c in actors.items() if j != i)
    rolls = 1 + int(test.advantage or trained)
    value = max(game.rng.number(f"wall/{i}/{j}", 20) for j in range(rolls))
    return max(value, test.floor) + test.modifier >= 17


def contact(tag, live, found):
    if tag in ("friend", "warnPair"):
        return Secrets().share(live, friends=True)[1]
    if tag in ("oneSecret", "twoSecrets"):
        n = 1 if tag == "oneSecret" else min(2, len(live))
        # Conditional on the private conversation actually having taken
        # place earlier. The warning about self-destruction is not a secret.
        if len(live) >= n:
            return Secrets(True, ("Kalyth",)).share(live, live[:n])[1]
    return Brief(hollow=tag == "inspect" and found)


def trace(game, tag, info, hero, leader, helper, eta, requested, *, roster=None):
    info_cost = int(tag == "inspect") + int(tag in ("friend", "oneSecret", "twoSecrets", "warnPair"))
    n = int(info.spent) * (min(2, len(info.grants)) if tag == "twoSecrets" else 1)
    info_cost += n
    game.tick += info_cost
    # The gift is one use for each participating PC, not party-wide
    # advantage. No double counting if a PC already has it.
    grant = 0
    for i in info.grants:
        p = game.party[i]
        if not p.heroic:
            p.heroic = True
            grant += 1
    initial = sum(p.heroic for p in game.party)
    game.shock = tag == "surprised" and not info.warning
    game.strategy = requested
    game.lead = leader
    game.alarm = 2 if tag == "late" else 1
    game.observer = helper
    seats = {p.i for p in game.party if p.awake}
    taking = {leader}
    if requested == "pair":
        taking.add(helper)
    if roster is not None:
        require(requested == "pair" and taking <= roster <= seats, "changed the active crew")
        taking = roster
    game.requested = frozenset(seats - taking) if requested != "together" else frozenset()
    if game.requested and game.steps["line"]:
        # L28 is safe to visit before removal. Return to the L27 lip
        # before using the existing L27-L16 station clock. One at a time.
        # For the posted plan the observer stays there.
        transit = sum(
            ceil(
                (
                    sum(game.shaft[i]["costs"][: game.shaft[i]["steps"].index("shaft")])
                    + 5
                    + (15 if game.party[i].h.climbing else 30)
                )
                / game.party[i].speed
            )
            for i in game.requested
        )
        game.tick += transit
        info_cost += transit
    before = sum(len(p.used) for p in game.party)
    finish(game)
    record = game.track
    posted = record["posted"]
    actions = game.events
    require(not posted or (helper in seats and helper != leader), "missing helper")
    if posted:
        hp = game.party[helper]
        record["paidAid"] = sum(
            name in ("Cure Wounds", "Healing Word", "Heal", "Mass Healing Word")
            for name, rank in hp.used[getattr(game, "used_before", 0) :]
        )
        record["buddyLost"] = int(hp.life.dead)
        record["leadLost"] = int(game.party[leader].life.dead)
        record["buddySafe"] = int(helper in game.out and bool(hp.hp or hp.life.stable))
        record["leadSafe"] = int(
            leader in game.out and bool(game.party[leader].hp or game.party[leader].life.stable)
        )
        record["hindered"] = int(bool(record["blocked"] or record["slow"] or record["missedClimb"]))
        record["earlyEnemy"] = int(
            bool(game.steps["acquired"] and game.queue.index("defenders") < game.queue.index(helper))
        )
        record["heroAid"] = int(leader == hero and record["rescued"] > 0)
        record["ownAid"] = int(helper == hero and record["rescued"] > 0)
        record["beforeMove"] = int(
            bool(game.steps["acquired"] and game.queue.index(helper) < game.queue.index(leader))
        )
        record["postDeath"] = int(record["rescued"] > 0 and record["leadLost"] > 0)
        record["postSafe"] = int(record["rescued"] > 0 and record["leadSafe"] > 0)
        record["unseen"] = int(record["down"] > 0 and not record["arrived"] and not record["turned"])
    record["fallback"] = int(bool(game.requested) and not (game.rear or posted))
    record["separate"] = int(requested == "solo" and bool(game.rear))
    record.update(
        boons=grant,
        heroSpend=initial - sum(p.heroic for p in game.party),
        known=int(info.warning),
        inspect=int(tag == "inspect"),
        hollow=int(info.hollow),
        shared=info.spent,
        consent=n,
        preparation=info_cost,
        shifted=int(bool(game.rear or posted)),
        present=1,
        cover=int(eta == 1),
        fit=int(bool(helper is not None)),
        attempt=int(bool(requested == "signal")),
    )
    require(record["heroSpend"] >= 0 and sum(len(p.used) for p in game.party) >= before, "unearned boost")
    return stamp(game) + [record[k] for k in EVENTS] + [
        TAGS.index(requested),
        leader + 1,
        0 if helper is None else helper + 1,
        eta or 0,
    ], actions


def study(game, policy):
    g = deepcopy(game)
    g.again = []
    g.waiting = False
    replay(g, policy)
    if not g.waiting:
        return [stamp(g) + [0] * (len(FIELDS) - len(KEYS))] * len(ARMS), []
    active = [p for p in g.party if p.awake]
    seats = tuple(p.i for p in active)
    (lead,) = set(seats) - dispatch_team(active, "solo")
    team = tuple(map(describe, active))
    offsets = dict.fromkeys(seats, 0)
    evidence = inspect(g, active)
    results = []
    witness = []
    cache = {}
    fixed = [g.shaft, g.mouth, *[x for p in g.party for x in (p.card, p.profile, p.aid, p.h)]]
    for tag in ARMS:
        info = contact(tag, seats, evidence)
        habit = tag if tag in HABITS else "familiar"
        helper = partner(team, lead, habit, offsets)
        buddy = helper.seat if helper else None
        eta = ETA(helper, 0, prone=habit == "rehearsed") if helper else None
        confirmed = bool(g.steps["line"] and tag != "unconfirmed")
        if tag in ("solo", "together"):
            action = tag
        elif tag == "warnPair":
            action = plan(info, team, lead, helper, eta, confirmed=confirmed, style="bold")
        elif tag == "independent":
            action = plan(info, team, lead, helper, eta, confirmed=confirmed)
            person = next(x for x in team if x.seat == lead)
            if action != "signal" and len(team) > 1 and person.independent and person.tough:
                action = "solo"
        elif tag in ("signal", "late", "pair"):
            action = ("pair" if tag == "pair" else "signal") if helper else "together"
        else:
            action = plan(
                info,
                team,
                lead,
                helper,
                eta,
                confirmed=confirmed,
                style=tag if tag in ("cautious", "bold") else "ordinary",
            )
        # These plans have identical declared decisions before the dice.
        key = (
            action,
            buddy,
            eta,
            (
                tag
                if tag in ("friend", "oneSecret", "twoSecrets", "inspect", "surprised", "late", "warnPair")
                else ""
            ),
        )
        if key not in cache:
            branch = deepcopy(g, {id(x): x for x in fixed})
            if buddy is not None:
                branch.used_before = len(branch.party[buddy].used)
            cache[key] = trace(branch, tag, info, g.hero, lead, buddy, eta, action)
        result, events = cache[key]
        results.append(result)
        if tag in ("ordinary", "late", "signal", "rehearsed") and events:
            witness.append((tag, events))
    return results, witness


def work(args):
    scope = args[0]
    *folders, health, books, out = map(Path, args[1:-2])
    i, n = map(int, args[-2:])
    jobs, opts, _, price = people.load(folders, health, books)
    maps, _ = checked()
    output = []
    for seed, seats, trio in sorted(basecases(scope))[i::n]:
        team, hero = people.crew((seed, seats, trio), opts)
        result = []
        for k, body in jobs.items():
            team[hero] = body
            for m in sorted(maps):
                g = Rescue(tuple(team), price, m, seed, maps[m], hero, "ordinary")
                g.cautious = True
                g.enter()
                try:
                    if not g.steps["mouth"]:
                        arms = [study(g, SUPPLIES[0])] * len(SUPPLIES)
                    else:
                        arms = [study(g, p) for p in SUPPLIES]
                except Exception as exc:
                    raise ValueError((seed, k, m, str(exc))) from exc
                result.append([k, m, arms])
        output.append([seed, result])
    (out / f"{i}.json").write_text(json.dumps(output, separators=(",", ":")))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("rally_trials", sys.argv[1:-1], int(sys.argv[-1]))
