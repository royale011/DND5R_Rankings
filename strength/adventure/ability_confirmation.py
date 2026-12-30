"""Fixed 1/2/4/8 fort tests. A stopped road is never rerolled or discarded."""

import json
import sys
from pathlib import Path
from unittest.mock import patch

from strength.adventure import intervention_trials
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.adventure.watch_carry import ledger
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import action_arrival as post
else:
    import action_arrival as post

N = intervention_trials.STEPS[-1]
SITE = post.original


def stamp():
    return [
        post.stamp(),
        sha(Path(__file__).read_bytes()),
        list(intervention_trials.STEPS),
    ]


def series(args, name, enabled, base):
    slot = args[1]
    data, proof = base
    if not post.day.assess(*data[:2], slot)["arrived"]:
        return []
    attach = SITE.attach
    address = SITE.address
    saved = []

    def record(g, *a, **kw):
        attach(g, *a, **kw)
        saved.append(
            digest(
                [
                    g.committed.elapsed,
                    [ledger(p) for p in g.party[:4]],
                    g.keeper,
                    g.patrol_start
                    if hasattr(g, "patrol_start")
                    else sorted(g.patrol.values()),
                    list(g.goods.bottles),
                ]
            )
        )

    def shifted(g, name):
        value = address(g, name)
        require(value.startswith("fort/"), "unexpected address")
        return value if rep == 0 else f"{value}/station-repeat/{rep}"

    rows = []
    with patch.object(SITE, "address", shifted), patch.object(SITE, "attach", record):
        for rep in range(N):
            saved.clear()
            row, charges = post.observe(args, name, enabled, data[0])
            require(
                saved
                and len(set(saved)) == 1
                and (not rows or rows[0][0] == saved[0])
                and (rep or encode([row, charges]) == encode(base))
                and charges[:5] == proof[:5],
                "unmatched arrival",
            )
            rows.append([saved[0], row, charges])
    return rows


def execute(cfg, j, prior):
    deck, opts, panels, cost = cfg
    case = post.pilot.draws()[j]
    crew, slot, bags = post.pilot.assign(case, opts)
    seed, h, opening = prior
    require(seed == case[0] and slot == h, "unrelated party")
    records = []
    for i, choice, lines in opening:
        k, hands = deck[i]
        require(choice == post.pilot.choice(hands, seed, slot), "different build")
        crew[slot], _, bags[slot] = hands[choice]
        offer = post.pilot.forge.kits.provision(tuple(bags))
        for index, line in enumerate(lines):
            for g, out, pay in line:
                args = tuple(crew), slot, seed, g, k, cost, panels[g], offer, "respond"
                try:
                    sample = series(args, k[0], bool(index), [out, pay])
                except Exception as error:
                    raise ValueError((seed, g, k, index, str(error))) from error
                if sample:
                    records.append([i, index, g, sample])
    return [seed, slot, records]


if __name__ == "__main__":
    src, earlier, out = map(Path, sys.argv[1:4])
    n = int(sys.argv[4])
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external"
    )
    if len(sys.argv) == 5:
        require(
            (earlier / "inputs.txt").read_bytes() == encode(post.stamp()), "version"
        )
        out.mkdir(exist_ok=True)
        pin = out / "inputs.txt"
        if not pin.exists():
            require(not list(out.glob("*.json")), "unstamped work")
            pin.write_bytes(encode(stamp()))
        require(pin.read_bytes() == encode(stamp()), "different version")
        jobs = [
            Job(
                str(i),
                [
                    sys.executable,
                    "-B",
                    __file__,
                    str(src),
                    str(earlier),
                    str(out),
                    str(n),
                    str(i),
                ],
                timeout=4800,
            )
            for i in range(n)
        ]
        errors = []
        for x in run_jobs(jobs, n):
            if x.exitcode or x.error or x.timed_out:
                errors.append(x.stderr.decode()[-1170:])
                if len(errors) == 1:
                    print(errors[0], flush=True)
        require(not errors and len(list(out.glob("*.json"))) == 572, str(errors[:1]))
    else:
        _, cfg = post.pilot.supply.deck(src)
        for j in range(int(sys.argv[5]), 572, n):
            prior = json.loads((earlier / f"{j}.json").read_bytes())
            f = out / f"{j}.json"
            if f.exists():
                require(json.loads(f.read_bytes())[:2] == prior[:2], "wrong opening")
                continue
            temp = f.with_suffix(".partial")
            temp.write_bytes(encode(execute(cfg, j, prior)))
            temp.replace(f)
