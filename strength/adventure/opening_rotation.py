"""Two real rotations for each L13 route that has a complete provisional equipment deck.

This is a road encounter, not a substitute for either complete adventure.
"""

import json
import sys
from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

if __package__:
    from . import opening_pilot as probe
else:
    import opening_pilot as probe


def conditions(j, deck):
    case = probe.draws()[j]
    for ix, (key, cards) in enumerate(deck):
        h = probe.choice(cards, case[0], case[1].index(0))
        yield (j, ix, h, False, "base")
        if key[0] in probe.supply.PLATE:
            yield (j, ix, h, False, "mobile")


def signature():
    names = (
        "opening_rotation.py",
        "opening_pilot.py",
        "opening_kit.py",
        "forge_defense.py",
        "road_safety.py",
        "road_verdict.py",
    )
    from strength.adventure.live_pilot import sha

    return {k: sha(Path(__file__).with_name(k).read_bytes()) for k in names}


def run(src, out, n):
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external"
    )
    out.mkdir(exist_ok=True)
    metadata = encode([signature(), probe.draws()])
    phase = out / "inputs.json"
    if not phase.is_file():
        phase.write_bytes(metadata)
    require(phase.read_bytes() == metadata, "different inputs")
    jobs = [
        Job(
            str(i),
            [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
            timeout=4200,
        )
        for i in range(n)
    ]
    fails = []
    for res in run_jobs(jobs, n):
        if res.exitcode or res.error or res.timed_out:
            fails.append([res.key, res.stderr.decode()[-690:]])
    require(not fails, str(fails[:2]))
    require(len(list(out.glob("*.jsonl"))) == 572, "missing start")


def worker(src, out, n, i):
    inputs, config = probe.supply.deck(src)
    deck = config[0]
    pin = digest(inputs)
    for j in range(i, 572, n):
        seed = probe.draws()[j][0]
        file = out / f"{seed}.jsonl"
        requests = list(conditions(j, deck))
        if file.exists():
            log = file.read_bytes().splitlines()
            require(
                len(log) == len(requests) + 1
                and json.loads(log[0]) == [pin, seed]
                and all(
                    json.loads(z)[0] == list(s)
                    for s, z in zip(requests, log[1:], strict=True)
                ),
                "incomplete restart",
            )
            continue
        rows = [encode([pin, seed])]
        for method in requests:
            try:
                rows.append(encode(probe.attempt(method, config)))
            except Exception as e:
                raise ValueError((seed, method, deck[method[1]][0])) from e
        temp = file.with_suffix(".partial")
        temp.write_bytes(b"\n".join(rows) + b"\n")
        temp.replace(file)


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    if len(sys.argv) == 4:
        run(src, out, n)
    else:
        worker(src, out, n, int(sys.argv[4]))
