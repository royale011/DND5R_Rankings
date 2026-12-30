"""L13 acceptance runs use full physical openings. Unimplemented kit types never enter the draw."""

import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path

from strength.adventure import road_safety, road_verdict
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

if __package__:
    from . import opening_kit as supply
else:
    import opening_kit as supply

forge = supply.forge
day = forge.day
N = 26


@lru_cache(None)
def partner(h):
    return forge.files.crew.named.single(h.kit.apply().hand.cls, h)


def assign(case, options):
    team, slot = forge.base.groups.crew(case, options)
    bags = [None if c is None else partner(c) for c in team]
    return team, slot, bags


def choice(config, seed, index):
    p = forge.base.timing.base.Stream(seed).number(f"opening/{index}", 10**12)
    for i, (_, mass, _) in enumerate(config):
        p -= mass
        if p <= 0:
            return i
    raise ValueError("incomplete allocation")


def schedule(deck):
    check = day.play.model.fresh()[:N]
    draw = Counter(v for _, _, party in check for v in party)
    require(len(draw) == 13 and set(draw.values()) == {6}, "unbalanced teams")
    covers = []
    for ix, (key, cards) in enumerate(deck):
        picked = set()
        for j, (seed, seats, _) in enumerate(check):
            h = choice(cards, seed, seats.index(0))
            picked.add(h)
            covers.append((j, ix, h, False, "base"))
            if key[0] in supply.PLATE:
                covers.append((j, ix, h, False, "mobile"))
        for h in sorted(set(range(len(cards))) - picked):
            # These additional inputs exercise the omitted hand, never its weight.
            covers.append(((ix + h) % N, ix, h, True, "base"))
    return sorted(covers)


def pack_info(plan):
    owners = plan.owners()
    require(owners is not None, "no room for shared supplies")
    left = list(plan.headroom)
    for who, weight in zip(owners, forge.kits.climb.LUGGAGE, strict=True):
        require(who in range(4), "unattended equipment")
        left[who] -= weight
    require(min(left) >= 0, "overburdened party")
    return (
        min(left),
        sum(left),
        sum(len(p.unknown) for p in plan.equipment),
        plan.purchase,
    )


@lru_cache(None)
def draws():
    return day.play.model.fresh()


def attempt(item, cfg):
    j, ix, h, _extra, kind = item
    deck, opt, panels, cost = cfg
    case = draws()[j]
    key, cards = deck[ix]
    hero, _, bag = cards[h]
    if kind == "mobile":
        require(
            key[0] in supply.PLATE and hero.kit.apply().hand.entry.seat.speed == 20,
            "wrong heavy control",
        )
        hero, bag, _ = supply.repack(key, supply.adjusted(hero, 30), "defense", True)
    team, slot, bags = assign(case, opt)
    team[slot] = hero
    bags[slot] = bag
    shipment = forge.kits.provision(tuple(bags))
    shape = pack_info(shipment)
    rows = []
    for g in day.MODES:
        args = (
            tuple(team),
            slot,
            case[0],
            g,
            key,
            cost,
            panels[g],
            shipment,
            "respond",
        )
        data = []

        def before(game, play=day.AIR.play, slot=slot, data=data):
            p = game.party[slot]
            data.append([p.ac, p.speed, list(p.used)])
            return play(game)

        from unittest.mock import patch

        with patch.object(day.AIR, "play", before), supply.charges():
            result = road_verdict.intercept(args)
        require(len(data) == 1, "extra departure")
        reg, *frame = result
        status = road_safety.admit("road", reg, frame, False)
        rows.append([g, data[0][:3], digest(reg), reg[:11], frame, status["first"]])
    return [item, case[0], slot, shape, rows]


def run(src, out, n):
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()),
        "external folder",
    )
    out.mkdir()
    tasks = [
        Job(
            str(i),
            [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
            timeout=3600,
        )
        for i in range(n)
    ]
    failures = []
    for task in run_jobs(tasks, n):
        if task.exitcode or task.error or task.timed_out:
            failures.append((task.key, task.stderr.decode()[-707:]))
    require(not failures, str(failures[:2]))
    require(len(list(out.glob("*.jsonl"))) == n, "missing shard")


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    if len(sys.argv) == 4:
        run(src, out, n)
    else:
        i = int(sys.argv[4])
        _, cfg = supply.deck(src)
        todo = schedule(cfg[0])
        with (out / f"{i}.jsonl").open("xb") as fp:
            for spec in todo[i::n]:
                try:
                    row = attempt(spec, cfg)
                except Exception as e:
                    raise ValueError((spec, cfg[0][spec[1]][0])) from e
                fp.write(encode(row) + b"\n")
