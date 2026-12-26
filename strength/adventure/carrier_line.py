"""A single prepared line. Assign it before the withdrawal without changing the initiative order."""

import sys
from collections import Counter
from contextlib import nullcontext
from itertools import product
from pathlib import Path
from unittest.mock import patch

from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import initiative_segments as setup
else:
    import initiative_segments as setup
T = setup.trials
ENGINE = setup.engine
ORDERS = ("original", "carrier")
TAPES = ("round", "attempt")
PURPOSES = ("reserve", *setup.arm.SHEETS)


def stamp():
    return [sha(Path(__file__).read_bytes()), setup.stamp(), ORDERS, TAPES, PURPOSES]


def offer(g):
    p = g.party[g.holding]
    return bool(
        g.knot
        and p.i in g.queue
        and p.active
        and p.awake
        and p.carry
        and not g.loose
        and not p.flying
        and not p.h.running
        and not p.h.climbing
        and p.pos[2] == 85
    )


def walk(
    cfg,
    case,
    idx,
    key,
    team,
    seat,
    mode,
    supplies,
    tag,
    active,
    rope,
    tape,
    *,
    trace=None,
):
    require(rope in ORDERS and tape in TAPES and tag in PURPOSES, "invalid treatment")
    scope = (
        nullcontext()
        if tag == "reserve"
        else setup.arm.apply(
            tag, seat, setup.arm.SHEETS[tag][2][0] if active else "off"
        )
    )
    slips = {}
    with scope:

        class Guard(ENGINE.FinalRoom):
            def start_escape(self):
                success = super().start_escape()
                if not success:
                    return success
                prior = self.line
                possible = offer(self)
                if rope == "carrier" and possible:
                    self.line = self.holding
                require(
                    self.line in self.queue and self.condition not in slips,
                    "bad position",
                )
                self.wall_count = Counter()
                slips[self.condition] = [
                    self.holding,
                    prior,
                    int(possible),
                    self.line,
                    list(self.queue),
                    int(self.knot),
                    [],
                    [],
                ]
                if trace is not None:
                    trace(self, "order")
                return success

            def roll(self, key, n=20):
                if not key.startswith("climb/wall/"):
                    return super().roll(key, n)
                i = int(key.split("/")[-1])
                require(
                    self.owner == i
                    and n == 20
                    and i in self.queue
                    and (self.line != i or not self.knot),
                    "unpaid wall",
                )
                self.wall_count[i] += 1
                index = self.wall_count[i]
                val = (
                    super().roll(key, n)
                    if tape == "round"
                    else self.rng.source.number(f"exit-check/{i}/{index}", n)
                )
                chk = self.party[i].h.entry.seat.actor["Athletics"]
                slips[self.condition][-2].append(
                    [self.turn, i, index, val, chk.modifier, chk.floor]
                )
                return val

            def move(self, p):
                original = self.line
                old = p.pos, p.path
                status = super().move(p)
                if self.line != original:
                    slips[self.condition][-1].append(
                        [self.turn, p.i, original, self.line]
                    )
                if trace is not None:
                    trace(self, "move", p, old)
                return status

            def defenders(self):
                status = super().defenders()
                if trace is not None:
                    trace(self, "guards")
                return status

        with (
            patch.object(ENGINE, "FinalRoom", Guard),
            T.assignment_entry.capture() as stamps,
            T.exit_masks.collect() as people,
            T.pilot.supply.charges(),
        ):
            body = ENGINE.scenario(
                case,
                idx,
                key,
                team,
                seat,
                cfg[0][3],
                cfg[1],
                mode,
                supplies,
                survey=True,
            )
        T.assignment_entry.check(stamps, T.assignment_entry.outcomes(body))
    return [stamps, body, people, slips]


def inputs(cfg, index):
    deck, opt, _, _ = cfg[0]
    case = T.pilot.draws()[index]
    team, slot, gear = T.pilot.assign(case, opt)
    for tag in PURPOSES:
        name = "Ref" if tag == "reserve" else setup.arm.SHEETS[tag][0]
        i = next(i for i, (k, _) in enumerate(deck) if k[0] == name)
        key, cards = deck[i]
        h = T.pilot.choice(cards, case[0], slot)
        team[slot], _, gear[slot] = cards[h]
        pack = T.pilot.forge.kits.provision(tuple(gear))
        for mode, active in product(T.core.GRIDS, (0,) if tag == "reserve" else (0, 1)):
            yield (
                [tag, i, h, mode, active],
                (cfg, case, i, key, tuple(team), slot, mode, pack, tag, active),
            )


def one(cfg, index):
    results = []
    for header, args in inputs(cfg, index):
        samples = []
        for tape, order in product(TAPES, ORDERS):
            # If the explosion never started or the assignment is unchanged
            # the earlier decision cannot yield a new effect.
            if order == "carrier" and all(
                not v[2] or v[1] == v[0] for v in samples[-1][1][3].values()
            ):
                result = samples[-1][1]
            else:
                result = walk(*args, order, tape)
            samples.append([[tape, order], result])
        results.append([header, samples])
    return [T.pilot.draws()[index][0], results]


def begin(src, out, n):
    require(
        not out.resolve().is_relative_to(ROOT.resolve())
        and 1 <= n <= 16
        and not out.exists(),
        "use external",
    )
    out.mkdir()
    (out / "inputs.txt").write_bytes(encode(stamp()))
    jobs = [
        Job(
            str(i),
            [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
            timeout=4300,
        )
        for i in range(n)
    ]
    errors = [
        t.stderr.decode()[-1486:]
        for t in run_jobs(jobs, n)
        if t.exitcode or t.timed_out or t.error
    ]
    require(not errors, str(errors[:2]))


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    if len(sys.argv) == 4:
        begin(src, out, n)
    else:
        cfg = T.core.bridge.setup(src)
        for j in range(int(sys.argv[4]), 572, n):
            try:
                (out / f"{j}.json").write_bytes(encode(one(cfg, j)))
            except Exception as ex:
                raise ValueError(j) from ex
