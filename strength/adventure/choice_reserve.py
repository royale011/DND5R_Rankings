"""Does reserving a known way out actually help? Charge the entire climb again."""

import json
import sys
from pathlib import Path
from unittest.mock import patch

from . import choice_giant as full
from . import choice_people as teams
from . import roles_engine
from .chain_catalog import require
from .fort_units import Body
from .secure_cases import Reserve
from .station_trials import dispatch

PLANS = ("normal", "own", "all", "release")
TRACE = ("held", "ready", "gateUse", "early", "unspent", "partyHeld", "spentByAlly")


class Remember(Reserve, roles_engine.Traveller):
    def slot(self, minimum, *, up=False):
        if not getattr(self, "saving", False) or getattr(self, "release", False):
            return Body.slot(self, minimum, up=up)
        return super().slot(minimum, up=up)


class Relief(full.Journey):
    def cycle(self, site):
        if self.strategy != "release":
            return super().cycle(site)
        prior = full.battle.Clash.player_turn

        def tactical(game, p):
            # A visible crisis can justify spending a previously held slot.
            # No access to the opponent's DC or future HP.
            p.release = bool(
                p.saving
                and (
                    p.hp * 2 <= p.life.maximum
                    or any(
                        t.active and not t.hp and t.vanish is None and game.sight_at(p.pos, 1, t.pos, 1, 120)
                        for t in game.party
                        if p is not t
                    )
                )
            )
            try:
                return prior(game, p)
            finally:
                p.release = False

        with patch.object(full.battle.Clash, "player_turn", tactical):
            return super().cycle(site)


def setup(team, cost, mode, seed, board, hero, strategy, controller=Relief):
    require(strategy in PLANS, "unknown budget")
    standard = roles_engine.Traveller

    def load(i, pos, card, profile, role):
        # Having a held slot is also an input to the triage policy. Only
        # actors that actually reserve it may use the Reserve subclass.
        holds = (
            strategy in ("all", "release") or strategy == "own" and i == hero
        ) and "Teleport" in card.kit.apply().hand.spells
        actor = Remember if holds else standard
        return actor(i, pos, card, profile, role)

    with patch.object(roles_engine, "Traveller", load):
        run = controller(team, cost, mode, seed, board, hero, "ordinary")
    run.strategy = strategy
    for j, p in enumerate(run.party):
        p.saving = "Teleport" in p.available and (
            strategy in ("all", "release") or strategy == "own" and j == hero
        )
        require(p.saving == isinstance(p, Remember), "reservation changed")
    return run


def study(team, cost, mode, seed, board, hero, strategy):
    run = setup(team, cost, mode, seed, board, hero, strategy)
    reached = run.enter()
    main = run.party[hero]
    before = list(main.used)
    ready = int(reached and "Teleport" in main.available and bool(main.slot(7)))
    observations = full.finish(run)
    seven = [k for k, n in main.used if n == 7]
    require(
        len(seven) <= 1
        and observations[full.METRICS.index("source")] == seven.count("Teleport")
        and observations[full.METRICS.index("hero7")] == len(seven),
        "source not equal to slot consumption",
    )
    if main.saving and strategy != "release":
        require(not seven or seven == ["Teleport"], "reserved position spent earlier")
    return observations + [
        int(main.saving),
        ready,
        seven.count("Teleport"),
        sum(n == 7 for k, n in before),
        int("Teleport" in main.available and not seven),
        sum(p.saving for p in run.party),
        sum(n == 7 for p in run.party if p is not main for k, n in p.used),
    ], seven[0] if seven else ""


def replay(case, choices, options, maps, cost):
    seed = case[0]
    team, hero = teams.crew(case, options)
    out = []
    for key, actor in choices.items():
        team[hero] = actor
        opportunity = ["Teleport" in p.kit.apply().hand.spells for p in team]
        for m, board in sorted(maps.items()):
            arms = {}
            for rule in PLANS:
                if rule == "own" and not opportunity[hero]:
                    arms[rule] = arms["normal"]
                elif rule == "all" and not any(q for i, q in enumerate(opportunity) if i != hero):
                    arms[rule] = arms["own"]
                elif rule == "release" and not any(opportunity):
                    arms[rule] = arms["normal"]
                else:
                    arms[rule] = study(tuple(team), cost, m, seed, board, hero, rule)
            out.append([key, m, arms])
    return seed, out


def work(args):
    *folders, health, books, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    jobs, options, _, cost = teams.load(folders, health, books)
    maps, _ = full.verify_geometry()
    rows = [
        replay(c, jobs, options, maps, cost) for c in sorted(teams.cases("all") + teams.cases("fresh"))[i::n]
    ]
    (out / f"{i}.json").write_text(json.dumps(rows, separators=(",", ":")))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("choice_reserve", sys.argv[1:-1], int(sys.argv[-1]))
