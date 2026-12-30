"""Approach to ordinary range, never spend an extra movement allowance."""

import json
import sys
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from strength.adventure import fort_heroes
from strength.adventure.chain_catalog import require
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

if __package__:
    from . import volunteer_crew as study
else:
    import volunteer_crew as study

INITIAL = fort_heroes.Heroes.player_turn
FOCUS = ("Pistol", "Hand Crossbow")


def goal(game, p, q, requested, totals):
    if not (
        requested == 5
        and p.card
        and p.card.far
        and p.card.far.name in FOCUS
        and p.stock.get("ammo")
        and p.awake
        and p.can_move
        and not q.card
        and q.hp
        and game.sight(p, q)
        and game.dist(p, q) > 5
    ):
        return requested
    target = p.card.far.reach
    require(target == 30 and target <= p.card.far.limit, "verify range")
    totals["possible"] += 1
    if game.sight(p, q, target):
        totals["held"] += 1
        return None
    totals["aim"] += 1
    return target


@contextmanager
def stop_short(hero, card, totals):
    def approach(g, p):
        if p.i != hero or p.card != card:
            return INITIAL(g, p)
        original = g.route

        def price(a, b, reach, *args, **kwargs):
            limit = goal(g, a, b, reach, totals) if a is p else reach
            if limit is None:
                return None
            option = original(a, b, limit, *args, **kwargs)
            if option and limit != reach:
                end = option[0][-1]
                if not g.sight_at(end, a.size, b.pos, b.size, limit):
                    totals["blocked"] += 1
                    return original(a, b, reach, *args, **kwargs)
            return option

        with patch.object(g, "route", price):
            return INITIAL(g, p)

    with patch.object(fort_heroes.Heroes, "player_turn", approach):
        yield


def evaluate(case, config):
    choices, opt, panels, cost, paths, special, _ = config
    seed = case[0]
    team, hero = study.base.groups.crew(case, opt)
    outcomes = []
    for key, hands in choices:
        if not hands[0][0].far or hands[0][0].far.name not in FOCUS:
            continue
        h = team[hero] = study.base.timing.base.Stream(seed).hand(hands, hero)
        plan = study.kits.provision(
            tuple(
                special[key] if i == hero else study.kits.kit(card)
                for i, card in enumerate(team)
            )
        )
        for day in study.base.tr.DAYS:
            for mode in study.base.tr.MODES:
                stat = Counter()
                with stop_short(hero, h, stat):
                    result = study.probe(
                        key,
                        tuple(team),
                        hero,
                        seed,
                        mode,
                        panels[mode],
                        cost,
                        paths[mode],
                        day,
                        plan,
                        "live",
                    )
                outcomes.append([key, day, mode, dict(stat), result])
    require(len(outcomes) == 8, "wrong short range roster")
    return outcomes


def run(src, out, n):
    require(
        not out.resolve().is_relative_to(ROOT.resolve())
        and not out.exists()
        and 1 <= n <= 16,
        "external storage",
    )
    out.mkdir()
    tasks = [
        Job(
            str(i),
            (sys.executable, "-B", __file__, str(src), str(out), str(i), str(n)),
            timeout=1800,
        )
        for i in range(n)
    ]
    for x in run_jobs(tasks, n):
        require(x.exitcode == 0, x.stderr[-1800:].decode())
    require(len(list(out.glob("*.json"))) == 572, "incomplete")


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    if len(sys.argv) == 4:
        run(src, out, int(sys.argv[3]))
    else:
        cfg = study.registry(src)
        for c in study.base.groups.cases("fresh")[int(sys.argv[3]) :: int(sys.argv[4])]:
            (out / (str(c[0]) + ".json")).write_text(
                json.dumps([c[0], evaluate(c, cfg)], separators=(",", ":"))
            )
