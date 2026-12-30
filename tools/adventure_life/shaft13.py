"""Play the original task with its paid initial state, then verify the separate corridor."""

from __future__ import annotations

import gzip
import multiprocessing
import os
import sys
from copy import deepcopy
from pathlib import Path
from time import monotonic_ns
from unittest.mock import patch

import rotate13 as driver
from linked13 import ROLES, roster
from power_grants import check
from strength.adventure import (
    assignment_entry,
    blast_corridor,
    blast_status,
    choice_giant,
    exit_masks,
    light_patrol,
)
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.physical_workers import physical_cpus
from support13 import bind, support
from support_check import read, table
from support_report import profile_trace
from support_trial import Recorder, instrument, sha

CONFIG = None


def resolve(g, before, events, seat):
    masks = exit_masks.census(g, events)
    origin = blast_status.last(g) if events["acquired"] else None
    state = dict(mask=masks, entry=origin, summary=events)
    if not origin or not events["blast"]:
        return state
    require(len(before) == 1 and not g.teleported, "blast order")
    z = deepcopy(g)
    state["prior"] = before[0]
    state["fall"] = blast_status.gravity(z, before[0])
    after = blast_status.last(z)
    state["land"] = after
    local = blast_corridor.eligible(after)
    if events["delivered"] or not local:
        return state
    if not z.out:
        if all(not q.hp for q in z.party if q.i not in z.absent and not q.pos[2]):
            state["alone"] = blast_status.uncovered(z)
        else:
            state["mobileBelow"] = True
        return state
    # An ally may be carrying a channel even without a spell slot.
    paths = []
    actual = []

    def charge(p):
        a = blast_payer(p)
        return (
            bool(
                a[0]
                or (p.level("Cleric") == 13 and p.stock["channel"] and p.can_present)
            ),
            *a[1:],
        )

    blast_payer = blast_corridor.payer

    def marker(*row):
        paths.append(row)

    with support(marker, actual.append), patch.object(blast_corridor, "payer", charge):
        state["post"] = blast_corridor.follow(z)
    state["actions"] = paths
    state["extra"] = actual
    require(blast_status.last(z) == after, "rewritten endpoint")
    return state


def worker(core, group, folder, src):
    os.sched_setaffinity(0, {core})
    env, actors, partners, paths, cases, meta, history = CONFIG
    record = Recorder()
    cache = []
    complete = choice_giant.finish

    def capture(g):
        start = assignment_entry.entrance(g)
        hp = []
        prior = g.deadline

        def blast():
            hp.append([p.hp for p in g.party])
            return prior()

        with patch.object(g, "deadline", blast):
            res = complete(g)
        # Do not run another branch inside the original actor's action ledger.
        cache.append((start, g, hp, dict(zip(choice_giant.METRICS, res, strict=True))))
        return res

    override = [
        (
            "events.clear()",
            "_begin(identity,slot)\n                        events.clear()",
        ),
        (
            "for card, weight, bag in choices[name]:",
            "for card, weight, bag in _partners[name]:",
        ),
        ('for task in ("station", "colossus"):', 'for task in ("colossus",):'),
    ]
    play = instrument(
        driver.play,
        override,
        _begin=record.begin,
        _partners=partners,
        admitted=lambda journal: support(record.keep, journal),
    )
    saved = []
    with light_patrol.lean(env) as board:
        for j in group:
            record.slots.clear()
            cache.clear()
            raw = profile_trace(src, j)
            with record.observe(), patch.object(choice_giant, "finish", capture):
                values = play(
                    board, actors, paths, cases[j], ROLES, "cleric", history[3]
                )[0]
            require(len(cache) == len(values) == len(record.slots) == 34, "lost branch")
            units = []
            for row, (key, slot, trace), (start, g, hp, status) in zip(
                values, record.slots, cache, strict=True
            ):
                actor, index, w, mode, mission = key
                prior, old = raw[((actor, mode, mission), index)]
                require(
                    g.mode == mode
                    and g.hero == slot
                    and digest([row, trace]) == digest([prior, old]),
                    "replay mismatch",
                )
                try:
                    result = resolve(g, hp, status, slot)
                except Exception:
                    print(
                        "visit",
                        j,
                        key,
                        blast_status.last(g) if status["acquired"] else "-",
                        flush=True,
                    )
                    raise
                check(actor, slot, result.get("extra", []), profile=index, share=w)
                units.append([key, start, digest(prior), result])
            data = [j, history[2][j], units]
            payload = encode(data)
            location = folder / f"{j}.gz"
            with location.open("xb") as f:
                f.write(gzip.compress(payload, compresslevel=1, mtime=0))
                f.flush()
                os.fsync(f.fileno())
            require(gzip.decompress(location.read_bytes()) == payload, "short write")
            saved.append([j, digest(data)])
    return saved


def run(data, root, src, out, smoke):
    global CONFIG
    require(
        out.is_absolute()
        and out.resolve().is_relative_to("/tmp")
        and not out.exists()
        and __debug__,
        "fresh test",
    )
    now = monotonic_ns()
    history = table(src)
    require(history[1] == "care" and len(history[2]) == 572, "unverified start")
    cfg = read(src / "binding.json")["control"]
    require(
        cfg["extra"] == bind() and driver.inputs_seal(data) == cfg["previous"],
        "changed source",
    )
    import support13

    for name, mark in cfg["files"].items():
        require(
            sha(Path(support13.__file__).with_name(name)) == mark, "program changed"
        )
    config = roster(data, root)
    require(digest(config[-1]) == digest(history[0]), "formation")
    CONFIG = (*config, history)
    cpus = physical_cpus()
    require(1 <= len(cpus) <= 6, "reserved workers")
    positions = (
        sorted(set(range(0, 572, 24)) | {20, 94, 205, 264, 531, 571})
        if smoke
        else list(range(572))
    )
    out.mkdir()
    with multiprocessing.get_context("fork").Pool(len(cpus)) as pool:
        evidence = pool.starmap(
            worker,
            [(cpu, positions[i :: len(cpus)], out, src) for i, cpu in enumerate(cpus)],
        )
    ticket = sorted(q for group in evidence for q in group)
    require([j for j, proof in ticket] == positions, "incomplete set")
    manifest = dict(
        eligible=False,
        smoke=smoke,
        link=history[3],
        seal=sha(Path(__file__)),
        evidence=ticket,
        wall=monotonic_ns() - now,
        cores=len(cpus),
    )
    (out / "accepted.json").write_bytes(encode(manifest))
    print(digest(ticket), len(ticket) * 34)


if __name__ == "__main__":
    run(*(Path(q) for q in sys.argv[1:5]), "--sample" in sys.argv[5:])
