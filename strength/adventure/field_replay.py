"""Two independently seeded sets of witnessed rolls, checked against the exact forest solution."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import multiprocessing
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction as F
from pathlib import Path
from random import Random

from . import field_challenges
from . import field_experiments as cases
from .field_profiles import _pin, physical_set, require
from .live_pilot import ROOT, encode, sha, write

BATCHES = (24787, 41113)
REPEATS = 128


def roll(count, dice, checks, offset):
    mod, floor, advantage, _ = checks
    face = max(dice[offset], dice[offset + 1]) if advantage else dice[offset]
    return max(face, floor) + mod >= count


def witnessed(scores, steps, hp, dice):
    """Joint damage is rolled once for the affected party. No replacement after a drop."""
    lost = 0
    failed = sum(not roll(12, dice, values[k], 2 * i) for i, (values, k) in enumerate(zip(scores, steps)))
    if failed >= 2:
        lost = dice[24] % (4 * (failed - 1)) + 1
    if lost >= min(hp):
        return 4 * lost, failed, 1, 1
    speech = sum(not roll(10, dice, s["Persuasion"], 8 + 2 * i) for i, s in enumerate(scores))
    if speech >= 2:
        lost += dice[25] % (4 if speech == 2 else 8) + 1
    if lost >= min(hp):
        return 4 * lost, failed, 1, 1
    final = []
    for i, values in enumerate(scores):
        k = max(("Athletics", "Acrobatics"), key=lambda n: field_challenges.probability(values[n], 10))
        miss = not roll(10, dice, values[k], 16 + 2 * i)
        final.append(lost + (dice[26 + i] if miss else 0))
    return sum(final), failed, 0, int(any(a >= b for a, b in zip(final, hp)))


def level_batch(directory, info, seed, out):
    level = info["level"]
    rows = cases.read_level(directory / "native", info)
    runs = Counter()
    estimates = Counter()
    native = {(r["key"], r["f"], r["a"], r["variant"]): r for r in rows}
    support = {tag: (ref, peer) for tag, ref, peer, _ in cases.arrangements(rows)}
    table = (directory / (str(level) + ".csv")).read_bytes()
    require(sha(table) == info["digest"], "unbound predictions")
    recorded = []
    for r in csv.DictReader(io.StringIO(table.decode())):
        key = (r["key"], int(r["f"]), int(r["a"]), r["variant"])
        entry = native[key]
        require(entry["digest"] == r["digest"], "selection drift")
        ref, peer = support[r["support"]]
        members = [entry["actor"], *ref["helpers"], peer["actor"]]
        party = tuple(map(cases.convert, members))
        hp = tuple(x["hp"] for x in members)
        assignment = tuple(r["trackChoice"].split(","))
        require(assignment == field_challenges.plan(party), "post-roll reassignment")
        rng = Random(int(sha(encode([seed, level, key, r["support"]])), 16))
        stream = hashlib.sha256()
        totals = Counter()
        for _ in range(REPEATS):
            # Provision every die before applying the outcome, including rolls
            # that a stop will make unnecessary. 24 divides across d4, d8, d12.
            dice = [rng.randrange(1, 21) for _ in range(24)]
            dice.extend([rng.randrange(24), rng.randrange(24)])
            dice.extend(rng.randrange(1, 7) for _ in range(4))
            raw, failed, stop, down = witnessed(party, assignment, hp, dice)
            stream.update(bytes([*dice, raw, failed, stop, down]))
            totals.update(
                dict(
                    forestRaw=raw,
                    trackRisk=int(failed >= 2),
                    forestStop=stop,
                    forestDown=down,
                    forestNoDamage=int(raw == 0),
                )
            )
        for name, v in totals.items():
            expected = F(r[name])
            estimates[name] += expected * REPEATS
            if name != "forestRaw" and expected in (0, 1):
                require(expected * REPEATS == v, "deterministic result not reproduced")
        runs.update(totals)
        recorded.append([*key, r["support"], stream.hexdigest(), dict(totals)])
    require(len(recorded) == info["pairs"], "missing action record")
    checks = len(recorded) * REPEATS
    blob = encode(recorded)
    write(out / f"{level}-{seed}.json", blob)
    return dict(
        level=level,
        batch=seed,
        checks=checks,
        hash=sha(blob),
        totals=dict(runs),
        expected={k: str(v) for k, v in estimates.items()},
        meanError={k: float((runs[k] - v) / checks) for k, v in estimates.items()},
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tests", required=True, type=Path)
    parser.add_argument("--work", required=True, type=Path)
    parser.add_argument("--workers", type=int, default=1)
    a = parser.parse_args()
    cpus = physical_set(a.workers)
    out = a.work.resolve()
    require(not out.is_relative_to(ROOT) and not out.exists(), "external location required")
    out.mkdir(parents=True)
    report = json.loads((a.tests / "report.json").read_bytes())
    require(
        report["producer"] == sha(Path(cases.__file__).read_bytes())
        and report["checks"] == sha(Path(field_challenges.__file__).read_bytes()),
        "engine changed",
    )
    args = [(a.tests, x, b, out) for x in report["levels"] if x["level"] in (3, 4, 5) for b in BATCHES]
    require(len(args) == 6, "require all forest levels")
    with ProcessPoolExecutor(
        a.workers, mp_context=multiprocessing.get_context("spawn"), initializer=_pin, initargs=(cpus,)
    ) as pool:
        futures = [pool.submit(level_batch, *job) for job in args]
        results = [f.result() for f in futures]
    write(
        out / "verified.json",
        encode(
            dict(
                edition="field-rolled-v1",
                repeats=REPEATS,
                batches=results,
                trials=sum(row["checks"] for row in results),
                producer=sha(Path(__file__).read_bytes()),
                source=sha((a.tests / "report.json").read_bytes()),
                rankingEligible=False,
            )
        ),
    )


if __name__ == "__main__":
    main()
