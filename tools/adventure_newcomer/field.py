"""Keep every party, both independent waves and both measurements of distance."""

from pathlib import Path
import sys, os, gzip, time
from time import perf_counter_ns as tick
from contextlib import nullcontext
from unittest.mock import patch
from collections import Counter
from strength.adventure import volunteer_rescue as patrol, light_patrol, roles_defence
from strength.adventure.validation import encode, digest
from strength.adventure.chain_catalog import require
from sheets import BASE, SUB, block_prior
from roster import prepare, write
from defence import shield

SEATS = (SUB, BASE, "Ref")


def run(src, dest, lane, parts, variant, limit=None):
    block_prior()
    init = tick()
    initial, pool, table, setup = prepare(src)
    paths, info = patrol.model.paths()
    require(not info["quarantined"], "review measurement first")
    slots = [key for key in initial[0] if key[0] in SEATS]
    require(len(slots) == 3, "seats")
    prefix = tick()
    receipts = []
    samples = []
    totals = Counter()
    actual = tick()
    with (
        (
            light_patrol.lean(initial)
            if variant in ("lean", "defense")
            else nullcontext(initial)
        ) as current,
        shield() if variant == "defense" else nullcontext(),
    ):
        jobs, opt, panels, cost = current
        for which, case in list(enumerate(table))[:limit][lane::parts]:
            slowed = tick()
            while (dest.parent / "wait").exists():
                require(tick() - slowed < 90_000_000_000, "pause was not released")
                time.sleep(0.08)
            seed = case[0]
            team, slot = patrol.base.groups.crew(case, opt)
            play = {}
            for key, index, shipment in patrol.led.assigned(case, pool):
                role = key[0]
                if role not in SEATS or variant == "defense" and role != SUB:
                    continue
                h = team[slot] = jobs[key][index][0]
                check = patrol.base.timing.base.Stream(seed).hand(jobs[key], slot)
                require(
                    h == check and h.far.name not in patrol.model.firing.FOCUS,
                    "unexpected tactical choice",
                )
                for grid, board in sorted(panels.items()):
                    for task in ("station", "colossus"):
                        prior = roles_defence.Defence.event
                        events = Counter()

                        def note(g, who, name, *args, **kw):
                            if who.i == slot:
                                events[name] += 1
                            return prior(g, who, name, *args, **kw)

                        start = tick()
                        with patch.object(roles_defence.Defence, "event", note):
                            if task == "station":
                                result = patrol.attempt(
                                    tuple(team),
                                    slot,
                                    seed,
                                    grid,
                                    key,
                                    cost,
                                    board,
                                    shipment,
                                    "respond",
                                )
                            else:
                                result = [
                                    None,
                                    patrol.led.crew.probe(
                                        key,
                                        tuple(team),
                                        slot,
                                        seed,
                                        grid,
                                        board,
                                        cost,
                                        paths[grid],
                                        task,
                                        shipment,
                                        "live",
                                    ),
                                ]
                        elapsed = tick() - start
                        totals[task + ":" + role] += elapsed
                        play[role, grid, task] = [result, dict(events)]
                        if limit is not None and which == 0 and role == SUB:
                            print(
                                grid,
                                task,
                                round(elapsed / 1e6, 3),
                                str(result)[:260],
                                dict(events),
                                flush=True,
                            )
            require(len(play) == (4 if variant == "defense" else 12), "coverage")
            receipts.append([which, case, [[*k, *v] for k, v in sorted(play.items())]])
            samples.append([which, tick() - actual])
    end = tick()
    payload = encode(receipts)
    target = dest / f"{lane}.json.gz"
    with target.open("xb") as f:
        f.write(gzip.compress(payload, compresslevel=1, mtime=0))
        f.flush()
        os.fsync(f.fileno())
    require(gzip.decompress(target.read_bytes()) == payload, "write")
    finish = tick()
    row = dict(
        variant=variant,
        jobs=len(receipts),
        start=init,
        prepared=prefix,
        load=setup,
        solve=actual,
        finished=end,
        closed=finish,
        calls=totals,
        timeline=samples,
        seal=digest(receipts),
    )
    write(dest / f"{lane}.json", row)
    print(
        lane,
        len(receipts),
        round((finish - init) / 1e9, 2),
        round((end - actual) / 1e9, 2),
        flush=True,
    )


if __name__ == "__main__":
    run(
        *map(Path, sys.argv[1:3]),
        int(sys.argv[3]),
        int(sys.argv[4]),
        sys.argv[5],
        *map(int, sys.argv[6:]),
    )
