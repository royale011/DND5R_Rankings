"""Can partial success occur even when the enemy still holds the road?"""

import json
import sys
from collections import Counter
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch

from strength.adventure import interpret_bank as talk
from strength.adventure import interpret_fight as words
from strength.adventure import lifeline_play as lifeline
from strength.adventure import lifeline_trip as trip
from strength.adventure import relief_patrol as road
from strength.adventure.chain_catalog import require
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

if __package__:
    from . import volunteer_confirm as model
else:
    import volunteer_confirm as model

led = model.files
base = led.base


class Departed(Exception):
    """The original team spent its evacuation resource before entering the fort."""


def field(team, forms, seat, seed, grid, board, cost, extra, *, register, method):
    require(not extra, "unregistered abilities")
    require(method in ("respond", "stand"), "unknown policy")
    g = road.install(talk.Mind, team, forms, seed, grid, board, cost, method)
    g.policy = words.ARMS[talk.ARM]
    g.initialize(seat)
    with patch.object(words.ask.study.sight, "hazards", words.ask.study.in_area):
        try:
            g.play()
        except lifeline.Travelled:
            z = trip.resolve(g)
            lifeline.reconcile(z, g.receipt)
            require(
                z["cast"] + z["scroll"] == z["trip"] == 1
                and not z["station"]
                and not z["joined"],
                "duplicate route",
            )
            require(
                z["actor"] in (1, 2, 3, 4)
                and not z["present"]
                & ~sum(1 << (i - 4) for i in g.observed_answers[z["actor"] - 1]),
                "unconfirmed passenger",
            )
            register.append(
                [
                    z["patrol"],
                    z["patrolDead"],
                    z["present"],
                    z["safe"],
                    z["dead"],
                    z["cast"],
                    z["scroll"],
                    z["slots"],
                    z["actor"],
                    z["signal"],
                    z["laterClear"],
                    g.messages,
                    g.receipt.get("payments", []),
                ]
            )
            raise Departed from None
    trip.clear_pending(g, "ended")
    require(
        not (g.book["start"] or g.book["cast"] or g.book["scroll"]),
        "new debit must carry forward",
    )
    _, s = base.timing.study.settle(g, base.timing.study.BASE, seat)
    success = s.finished == "cleared"
    left = trip.day.observe(s.men, 7 if success else 0)
    register.append(
        [
            left.safe,
            left.dead,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            g.book["signal"],
            int(success),
            g.messages,
            [],
        ]
    )
    return s, base.timing.study.depart(s) if success else None


def attempt(team, slot, seed, mode, k, cost, b, plan, method):
    records = []

    def install(*args):
        return field(*args, register=records, method=method)

    h = team[slot]
    short = h.far and h.far.name in model.firing.FOCUS
    with (
        patch.object(base.timing, "path", install),
        model.firing.stop_short(slot, h, Counter()) if short else nullcontext(),
    ):
        try:
            output = led.crew.probe(
                k, team, slot, seed, mode, b, cost, None, "station", plan, "live"
            )
        except Departed:
            require(len(records) == 1, "two endpoints")
            output = None
    require(records and all(v == records[0] for v in records), "changed road")
    return [records[0], output]


def play(c, registered, bundle, method):
    seed = c[0]
    jobs, opt, panels, cost = registered
    team, seat = base.groups.crew(c, opt)
    rows = []
    for k, idx, plan in led.assigned(c, bundle):
        team[seat] = jobs[k][idx][0]
        for m, p in sorted(panels.items()):
            try:
                records = attempt(tuple(team), seat, seed, m, k, cost, p, plan, method)
            except Exception as exc:
                raise ValueError((seed, k, m)) from exc
            rows.append([idx, m, records])
    return [seed, rows]


def run(src, out, n, method):
    require(
        not out.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16,
        "external output",
    )
    out.mkdir()
    tasks = [
        Job(
            str(i),
            (
                sys.executable,
                "-B",
                __file__,
                str(src),
                str(out),
                str(i),
                str(n),
                method,
            ),
            timeout=3200,
        )
        for i in range(n)
    ]
    problems = []
    for j in run_jobs(tasks, n):
        if j.exitcode:
            print(j.stderr.decode()[-1380:], flush=True)
            problems.append(j.key)
    require(not problems and len(list(out.glob("*.json"))) == 572, "missing trials")


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    if len(sys.argv) == 5:
        run(src, out, int(sys.argv[3]), sys.argv[4])
    else:
        deck, _, config = led.prepare(src)
        bundle = led.bundles(deck)
        for c in model.fresh()[int(sys.argv[3]) :: int(sys.argv[4])]:
            (out / (str(c[0]) + ".json")).write_bytes(
                json.dumps(
                    play(c, config, bundle, sys.argv[5]), separators=(",", ":")
                ).encode()
            )
