"""Finite L28 retries on the *same* party, with a single conditional d20 for dispelling."""

from __future__ import annotations

import gzip
import json
import multiprocessing
import sys
from copy import deepcopy
from pathlib import Path
from time import monotonic_ns
from unittest.mock import patch

import rotate13 as driver
from linked13 import roster
from strength.adventure import choice_giant
from strength.adventure import engine_retry as attempt
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.physical_workers import physical_cpus
from support13 import support
from support_check import read, table
from support_trial import sha

import shaft13

BASE = shaft13.resolve


def replay(g, face):
    before = attempt.snapshot(g)
    calls = []
    trace = []
    sequence = []
    exits = []
    history = []

    def notice(*row):
        trace.append(row)

    primary = attempt.ESCAPE

    def exit_stage(game):
        require(not exits, "duplicate extraction")
        hp = []
        trigger = game.deadline

        def mark():
            hp.append([q.hp for q in game.party])
            return trigger()

        with patch.object(game, "deadline", mark):
            result = primary(game)
        exits.append((game, hp, dict(zip(choice_giant.METRICS, result, strict=True))))
        return result

    with patch.object(attempt, "ESCAPE", exit_stage), support(notice, calls.append):
        limit = 1 + sum(p.hp for p in g.party) // 2
        while True:
            num = len(sequence) + 1
            entry = attempt.sequence(
                g,
                "dispel" if num == 1 else "touch",
                attempt.snapshot(g),
                face=face if num == 1 else None,
                attempt=num,
            )
            sequence.append(entry)
            if entry[1] != "failed":
                break
            require(
                all(t.hp for t in g.party if t.i not in g.absent) and entry[7] >= 2,
                "unpaid contact",
            )
            if not any(
                q.i not in g.absent and q.awake and q.hp * 2 > q.life.maximum
                for q in g.party
            ):
                break
            require(num <= limit, "unbounded search")
    if exits:
        [(game, hp, status)] = exits
        history = BASE(game, hp, status, g.hero)
    return dict(
        opening=before, attempts=sequence, events=trace, bills=calls, exit=history
    )


def extension(g, hp, status, slot):
    if not status["engine"] or status["acquired"]:
        return {}
    require(
        not g.picked and not hp and not g.teleported and not g.out, "different world"
    )
    original = attempt.snapshot(g)
    record = dict(initial=original, spot=status, slot=slot)
    u = deepcopy(g)
    preview = replay(deepcopy(u), None)
    if preview["attempts"][0][1] == "needs-care":
        trace = []
        cost = []

        def log(*args):
            trace.append(args)

        with support(log, cost.append):
            result = attempt.settle(u, "step")
        record.update(
            recovered=result, observed=trace, paid=cost, contact=preview["attempts"][0]
        )
        if result[5] in ("dead", "expiry"):
            return record
        attempt.stand_up(u)
        preview = replay(deepcopy(u), None)
    first = preview["attempts"][0]
    payer = first[3]
    if payer >= 0:
        value = u.party[payer].h.entry.casting
        copies = []
        for d in range(1, 21):
            alt = replay(deepcopy(u), d)
            q = alt["attempts"][0]
            require(q[3] == payer and q[4] == value + d, "unseen roll changed payer")
            copies.append(alt)
        require(copies[first[4] - value - 1] == preview, "actual draw not reproduced")
        record["offset"] = value
    else:
        copies = [preview]
    require(original == attempt.snapshot(g), "changed original")
    return dict(**record, observedRoll=first[4], cases=copies)


def run(data, root, history, first, out):
    require(
        __debug__ and not out.exists() and out.resolve().is_relative_to("/tmp"),
        "new target",
    )
    now = monotonic_ns()
    proof = read(first / "accepted.json")
    state = table(history)
    require(
        proof["seal"] == sha(Path(shaft13.__file__))
        and proof["link"] == state[3]
        and not proof["smoke"]
        and len(proof["evidence"]) == 572,
        "shaft evidence",
    )
    schedule = []
    for j, sig in proof["evidence"]:
        v = json.loads(gzip.decompress((first / f"{j}.gz").read_bytes()))
        require(digest(v) == sig and v[0] == j, "prior stop")
        if any(
            item["summary"]["engine"] and not item["summary"]["acquired"]
            for *_, item in v[-1]
        ):
            schedule.append(j)
    require(
        driver.inputs_seal(data)
        == read(history / "binding.json")["control"]["previous"],
        "drift",
    )
    roster_u = roster(data, root)
    require(digest(roster_u[-1]) == digest(state[0]), "wrong roster")
    shaft13.CONFIG = (*roster_u, state)
    cpus = physical_cpus()
    require(1 <= len(cpus) <= 6, "worker budget")
    out.mkdir()
    with (
        patch.object(shaft13, "resolve", extension),
        multiprocessing.get_context("fork").Pool(len(cpus)) as pool,
    ):
        packets = pool.starmap(
            shaft13.worker,
            [
                (cpu, schedule[i :: len(cpus)], out, history)
                for i, cpu in enumerate(cpus)
            ],
        )
    done = sorted(q for rows in packets for q in rows)
    require([j for j, sig in done] == schedule, "incomplete")
    meta = dict(
        eligible=False,
        episode=sha(Path(__file__)),
        rules=attempt.stamp(),
        prior=digest(proof["evidence"]),
        records=done,
        elapsed=monotonic_ns() - now,
    )
    (out / "complete.json").write_bytes(encode(meta))
    print(len(schedule), digest(done))


if __name__ == "__main__":
    run(*(Path(s) for s in sys.argv[1:]))
