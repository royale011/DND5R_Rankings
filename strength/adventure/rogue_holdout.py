"""Prospective follow-up: no voluntary advance when only a safer escape is wanted."""

import sys
from functools import lru_cache
from pathlib import Path
from unittest.mock import patch

from strength.adventure import rotation_scoring, style_trials, volunteer_confirm
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import skirmish_trials as previous
else:
    import skirmish_trials as previous

WAVES = (362143, 362173)
METHODS = ("aim", "step", "pressure")
OPTIONS = tuple(
    (plan, name, arm)
    for plan in METHODS
    for name, arm in ((previous.ROGUE, "off"), (previous.SWORD, "both"))
)


@lru_cache(1)
def draws():
    with patch.object(volunteer_confirm, "WAVES", WAVES):
        result = volunteer_confirm.fresh()
    starts = tuple(rotation_scoring.Start(*v) for v in result)
    old = previous.pilot.draws() + style_trials.cases()
    rotation_scoring.Rotation((starts[:286], starts[286:]), tuple(t[0] for t in old))
    return tuple(result)


class Pressure(previous.skirmish.Tracking):
    def strike(self, p, key):
        if (
            self.approach_rogue
            or p.i != self.seat
            or self.owner != p.i
            or key != "attack/0"
            or not p.awake
        ):
            return super().strike(p, key)
        nearby = [e for e in self.order_targets(p) if e.awake and self.dist(p, e) <= 5]
        if not nearby or (p.hp * 2 > p.life.maximum and p.pos == self.starts.get(p.i)):
            return super().strike(p, key)
        nearest = min(self.order_targets(p), key=lambda u: self.dist(p, u))
        # With an incapacitated foe first or no clear route, keep the regular choice.
        if (
            not nearest.awake
            or not p.bonus
            or not previous.skirmish.plan(
                self, p, nearest, True, dash=self.rule_name == "both"
            )
        ):
            return super().strike(p, key)
        self.approach_rogue = True
        try:
            return super().strike(p, key)
        finally:
            self.approach_rogue = False


def stamp():
    return [sha(Path(__file__).read_bytes()), WAVES, OPTIONS, previous.stamp()]


def run(cfg, j):
    cohort = draws()
    # The two original tactics are unchanged. Pick one tactic before both missions.
    seed, slot = cohort[j][0], cohort[j][1].index(0)
    rows = [[], []]
    for method in METHODS:
        options = tuple(option for option in OPTIONS if option[0] == method)
        cls = Pressure if method == "pressure" else previous.skirmish.Tracking
        with (
            patch.object(previous.skirmish, "Tracking", cls),
            patch.object(previous, "OPTIONS", options),
            patch.object(previous.pilot, "draws", lambda: cohort),
        ):
            x, y, mass, raw = previous.run(cfg, j)
            require(seed == x and slot == y and len(raw) == 4, "changed party")
            if method == "aim":
                kit = mass
            require(mass == kit, "changed supply")
            rows[0].extend(raw[:2])
            rows[1].extend(raw[2:])
    return [seed, slot, kit, rows[0] + rows[1]]


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external"
    )
    if len(sys.argv) == 4:
        out.mkdir()
        (out / "inputs.txt").write_bytes(encode(stamp()))
        jobs = [
            Job(
                str(i),
                [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
                timeout=5500,
            )
            for i in range(n)
        ]
        errors = [
            x.stderr.decode()[-1494:]
            for x in run_jobs(jobs, n)
            if x.exitcode or x.timed_out or x.error
        ]
        require(not errors, str(errors[:1]))
    else:
        cfg = previous.core.bridge.setup(src)
        for j in range(int(sys.argv[4]), 572, n):
            (out / f"{j}.json").write_bytes(encode(run(cfg, j)))
