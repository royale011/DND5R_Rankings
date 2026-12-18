"""Keep the actual courtyard outcome when testing how long an early intervention can help."""

import json
import sys
from collections import Counter
from pathlib import Path

from .chain_catalog import require
from .militia_replay import draw, tape
from .station_cards import HOLD, load
from .station_controls import lineup, methods
from .station_hall import round_
from .station_party import Yard
from .station_pressure import Office, templates
from .station_trials import SEEDS, SIGNATURE, SIZES, dispatch, jobs, setup

CASES = (
    "blind",
    "sight",
    "holdReaction",
    "waitOnce",
    "noGrantedWall",
    "noWall",
    "nearLimit",
    "forward",
    "stepNeed",
)
WINDOWS = (3, 4, 5, 6, 8)
READ = ("norUp", "norDead", "allUp", "allDown", "neutralized", "up", "dead", "nor", "dying")


def continuation(game, layout, *, keep):
    # Re-run the whole opening with the same events. Guards can move
    # only on their individual initiative, after responding to the enemy.
    office = Office(layout, "entered", game.dice, trace=game.log is not None)
    office.station = game.station
    office.guards = tuple(game.room.guards)
    game.room = office
    initial = game.run()
    require(office.turn == 1, "inactive room")
    seen = {1: initial}
    order = tuple(k - 6 for k in game.order if k >= 6)
    ward = game.sp.ward if keep else None
    for rnd in range(2, 9):
        if ward:
            # This side of the comparison assumes no new hostile interference
            # with the caster. A held demon still retries at each turn end.
            office.turn += 1
            require(office.gate.blocked, "no silent reseal")
            for seat in order:
                if (
                    not seat
                    and ward == HOLD
                    and max(game.dice.d(f"yard/hold-end/{rnd}/{j}") for j in (1, 2)) + 9 >= game.sp.dc
                ):
                    ward = None
                elif seat == 1:
                    office.guard_turn(0)
                elif seat == 2:
                    for j in range(1, 5):
                        office.guard_turn(j)
        else:
            round_(office, order)
        require(office.turn == rnd, "lost turn")
        if rnd in WINDOWS:
            seen[rnd] = office.result()
    return seen


def sample(t, seed, frames, active):
    controls = methods()
    results = {k: Counter() for k in CASES}
    for i in range(SIZES["fresh"]):
        number = seed * 10000 + i
        team = lineup(draw(t, number))
        rolls = tape(number)
        base = None
        for key in CASES:
            choice = controls[key]
            field = frames[choice.span]
            # S3 is translated, never stretched, between the sight-line arms.
            game = Yard(field, team, rolls, choice)
            hold = continuation(game, active, keep=True)
            release = (
                hold
                if not game.sp.ward
                else continuation(Yard(field, team, rolls, choice), active, keep=False)
            )
            if base is None:
                base = hold
            counter = results[key]
            counter.update(
                {
                    k: hold[1][k]
                    for k in ("open", "interrupted", "maintained", "counterHall", "partyDown", "uses")
                }
            )
            for rnd in WINDOWS:
                for after, observations in (("keep", hold), ("release", release)):
                    result = observations[rnd]
                    for name in READ:
                        counter[f"{after}{rnd}_{name}"] += result[name]
                    counter[f"{after}{rnd}_gain"] += result["norUp"] and not base[rnd]["norUp"]
                    counter[f"{after}{rnd}_loss"] += base[rnd]["norUp"] and not result["norUp"]
    return results


def work(args):
    *paths, out = map(Path, args[:-2])
    j, n = map(int, args[-2:])
    cards = load(*paths, SIGNATURE)
    frames, ruler = setup()
    hall, other = templates()
    require(ruler == other, "rebuild paired geometry")
    todo = [(m, t, b) for t in jobs(cards, "fresh") for b in SEEDS["fresh"] for m in frames]
    data = [(t[0], b, m, sample(t, b, frames[m], hall[m])) for m, t, b in todo[j::n]]
    (out / f"{j}.json").write_text(json.dumps(data), encoding="utf8")


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("station_link", sys.argv[1:-1], int(sys.argv[-1]))
