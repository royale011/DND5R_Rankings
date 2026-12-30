"""L27 checkpoint branches: transport, revival, withdrawal and paid delivery."""

import json
import sys
from collections import Counter
from copy import deepcopy
from pathlib import Path

from . import choice_giant as full
from . import choice_people as people
from . import choice_probe
from .chain_catalog import require
from .reclaim_life import QUICK, Aid, Kit
from .reclaim_move import Policy, boards, carry_home, secure
from .reclaim_pause import pause
from .reclaim_scene import Expedition, dead, passed, resume, stable
from .station_trials import dispatch

# The plan is specified before the encounter. Never select the best replay.
CARGO = Policy()
PLANS = {
    "continue": (None, None, False),
    "carry": (None, CARGO, False),
    "safe": (None, CARGO, True),
    "divine": (Kit(), CARGO, True),
    "stone": (Kit(300), CARGO, True),
    "large": (Kit(500), CARGO, True),
    "spent": (Kit(300, divine=False), CARGO, True),
    "hour": (Kit(500, divine=False), CARGO, True),
    "noHour": (Kit(500, divine=False, hour=False), CARGO, True),
    "reserve": (Kit(300, reserve=True), CARGO, True),
    "extract": (Kit(300), CARGO, False),
    "two": (None, Policy(hands=2), False),
    "wear": (None, Policy(stage=False, spare=False), False),
    "heavy": (None, Policy(mass=(200,) * 4), False),
}
BREAKS = {
    "restOnly": (None, "hour"),
    "restDivine": (Kit(), "hour"),
    "restStone": (Kit(300), "hour"),
    "restLarge": (Kit(500), "hour"),
    "low": (Kit(300), "urgent"),
    "exhausted": (Kit(300), "expended"),
    "closedBook": (Kit(300), "noBook"),
    "healers": (Kit(300), "ready"),
    "prayer": (Kit(300), "prayer"),
}
PLANS.update((k, (v[0], CARGO, True)) for k, v in BREAKS.items())
FIELDS = (
    "delivered",
    "returned",
    "engine",
    "acquired",
    "atDoor",
    "paid",
    "arrived",
    "hours",
    "lastExit",
    "totalSlots",
    "otherSlots",
    "pending",
    "before",
    "restored",
    "cached",
    "home",
    "passed",
    "dead",
    "divine",
    "quick",
    "long",
    "spentStone",
    "handover",
    "tardy",
    "wait",
    "inPlace",
    "haul",
    "barbed",
    "leftBolt",
    "later",
    "alone",
    "split",
    "stage",
    "reached",
    "heroCast",
    "regenDeath",
    "regenOutside",
    "pendingAfter",
    "near",
    "earlier",
    "outside",
    "rest",
    "resters",
    "healed",
    "dice",
    "prayer",
    "pact",
    "arcane",
    "clearedBolt",
    "stays",
    "wiped",
)


def replay(game, plan):
    rule, cargo, safe = PLANS[plan]
    lost = dead(game)
    start = game.tick
    record = Counter()
    actions, stowed, carried = [], [], []
    handover = []
    record.update(earlier=len(game.first_risk))
    checkpoint = game.steps["mouth"] and not game.steps["engine"]
    if checkpoint:
        record.update(before=lost, wait=stable(game))
    aid = (
        Aid(game, rule) if rule and game.steps["mouth"] and (checkpoint and lost or plan in BREAKS) else None
    )
    if checkpoint and lost:
        if rule:
            aid.run(game)
            actions = aid.actions
            handover = aid.transfers
            record["handover"] = len(handover)
            record["tardy"] = int(bool(aid.missed))
        record["inPlace"] = game.tick - start
        restored = lost ^ dead(game)
        require(restored == sum(1 << a[3] for a in actions), "invented resurrection")
        record.update(
            restored=restored,
            heroCast=sum(a[2] == game.hero for a in actions),
            quick=sum(a[4] == QUICK for a in actions),
            long=sum(a[4] != QUICK for a in actions),
            divine=sum(a[5] == 0 for a in actions),
            spentStone=sum(a[5] > 0 for a in actions),
        )
        if cargo and dead(game):
            stowed = secure(game, cargo)
            record.update(
                cached=sum(1 << row[0] for row in stowed),
                haul=sum(row[2] for row in stowed),
                alone=int(bool(stowed) and dead(game).bit_count() == 3),
                split=sum(row[5] for row in stowed),
                stage=sum(row[4] for row in stowed),
            )
    if plan in BREAKS:
        record.update(pause(game, BREAKS[plan][1], aid))
    # The original restart always pulls a bolt even if that risks dropping
    # a 1 HP friend. The alternative leaves it in, including the speed loss.
    kept = []
    if checkpoint:
        for p in game.party:
            if p.bolt and not p.life.dead:
                record["barbed"] += 1
                if safe and p.hp <= 8:
                    kept.append(p)
                    p.bolt = False
        record["leftBolt"] = len(kept)
        resume(game)
        for p in kept:
            p.bolt = True
    values = full.finish(game)
    outcome = dict(zip(full.METRICS, values, strict=True))
    for field in FIELDS[:12]:
        record[field] = outcome[field]
    if stowed:
        carried = carry_home(game, stowed, cargo)
        if not game.teleported and game.out:
            record["near"] = record["cached"]
    record.update(
        home=sum(1 << a[0] for a in carried),
        passed=passed(game),
        dead=dead(game),
        reached=int(bool(game.out) and not game.teleported),
        later=game.tick - start,
    )
    record["outside"] = sum(1 << i for i in game.out if game.party[i].hp or game.party[i].life.stable)
    record["stays"] = sum(1 << p.i for p in game.party if p.bolt and p.hp)
    record["wiped"] = int(record["dead"] == 15)
    require(
        not record["outside"] & record["dead"] and not record["passed"] & ~record["outside"],
        "unverified return",
    )
    record["regenDeath"] = record["restored"] & record["dead"]
    record["regenOutside"] = record["restored"] & record["passed"]
    record["pendingAfter"] = record["restored"] & ~(record["dead"] | record["passed"])
    require(
        record["dead"].bit_count() == outcome["dead"] and record["passed"].bit_count() == outcome["crossed"],
        "unidentified survivors",
    )
    require(
        record["home"] & ~record["near"] == 0
        and record["cached"] & ~record["dead"] == 0
        and not record["restored"] & record["cached"]
        and record["quick"] + record["long"] == len(actions),
        "contradictory outcome",
    )
    return values, [record[k] for k in FIELDS], [actions, stowed, carried, handover]


def verify_old(key, values, old):
    if key is None:
        require(old == values, "different results before rescue")
    else:
        x = dict(zip(full.METRICS, values, strict=True))
        require(
            [x[f] for f in ("mouth", "delivered", "returned", "crossed", "dead")]
            == [old[i] for i in (0, 4, 5, 6, 7)],
            "changed validation panel",
        )


def play(g, *, old=None, held=None, entry=None, arms=PLANS, fresh=None):
    entered = g.enter()
    if entry is not None:
        require((not entered and g.steps["mouth"]) or old == entry, "unmatched prior")
        if not entered and g.steps["mouth"]:
            require(full.finish(g) == entry, "history before recovery changed")
    eligible = bool(not entered and g.steps["mouth"] and dead(g))
    if eligible:
        # No extension for the gear risk of a later, unplayed encounter.
        require(g.traps_over, "unobserved clearance")
    detail = {}
    variant = None
    if g.first_risk:
        variant = fresh()
        variant.cautious = True
        variant.enter()
        require(variant.first_risk == g.first_risk, "different entry decisions")
    rows = []
    oldvalue = None
    for plan in arms:
        if rows and (not g.steps["mouth"] or entered and not variant and plan not in BREAKS):
            rows.append(rows[0])
            continue
        branch = deepcopy(variant if variant and PLANS[plan][2] else g) if g.steps["mouth"] else g
        vals, row, trace = replay(branch, plan)
        if plan == "continue":
            oldvalue = vals
            if old is not None:
                verify_old(held, vals, old)
        if plan in ("carry", "two", "wear", "heavy") and vals != oldvalue:
            # Waiting can expire Inspiration, but not change the opening.
            changed = [k for k, v, w in zip(full.METRICS, oldvalue, vals, strict=True) if v != w]
            detail.setdefault("changes", {})[plan] = changed
        rows.append(row)
        if eligible and (plan in ("carry", "divine", "stone", "large", "spent", "hour")):
            detail[plan] = trace
    if eligible:
        detail["clock"] = [
            g.tick,
            g.previous.order,
            g.cleared.rnd,
            g.cleared.order,
            [(p.i, g.deaths[p.i].rnd, g.deaths[p.i].order, p.life.cause) for p in g.party if p.life.dead],
        ]
    return rows, detail


def work(args):
    part = args[0]
    *folders, health, books, prior, out = map(Path, args[1:-2])
    i, n = map(int, args[-2:])
    jobs, opts, _, price = people.load(folders, health, books)
    maps, _ = boards()
    held = part == "held"
    cases = {
        "main": lambda: people.cases("all") + people.cases("fresh"),
        "held": choice_probe.cases,
        "test": lambda: people.cases("check"),
    }[part]()
    history = dict(json.loads((prior / ("verify" if held else "continue") / "sums.json").read_bytes()))
    rows = []
    for case in sorted(cases)[i::n]:
        seed = case[0]
        team, hero = people.crew(case, opts)
        if held:
            records = [(k, m, None, old) for k, m, *old in history[seed] if not k.endswith("/test")]
        else:
            post = {(k, m): v for k, m, ledger, v in history[seed]}
            file = prior / "routeA" / f"{seed}.done"
            if not file.is_file():
                file = prior / "routeB" / file.name
            actual, ref = json.loads(file.read_bytes())
            require(seed == actual, "unmatched seed")
            records = [(k, m, arms[0], post.get((k, m), arms[0])) for k, m, arms in ref]
        result = []
        for k, m, entry, old in records:
            if m not in maps:
                continue
            team[hero] = jobs[k]

            def make(team=tuple(team), m=m, seed=seed, hero=hero):
                return Expedition(team, price, m, seed, maps[m], hero, "ordinary")

            g = make()
            try:
                values, trace = play(g, old=old, held=True if held else None, entry=entry, fresh=make)
            except Exception as e:
                raise ValueError((seed, k, m, str(e))) from e
            result.append([k, m, values, trace])
        require(len(result) == len(jobs) * len(maps), "missing job")
        rows.append((seed, result))
    (out / f"{i}.json").write_text(json.dumps(rows, separators=(",", ":")))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("reclaim_trials", sys.argv[1:-1], int(sys.argv[-1]))
