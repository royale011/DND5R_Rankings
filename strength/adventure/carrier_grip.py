"""Try a DC 12 handhold once on a paid rope descent, with a visible ally still needing the line."""

import sys
from collections import defaultdict
from pathlib import Path
from unittest.mock import patch

from strength.adventure.chain_catalog import read, require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import carrier_rolls as prior
else:
    import carrier_rolls as prior
trial = prior.trial
HERE = "/adventureData/0/data/4/entries/8/entries/5/entries/19/entries/2"
CHECK = "11896e6c26dd2435b0bc55bb9e4f223d82252710d4eec78bae6671a38834fbec"


def stamp():
    require(digest(read("adventure/adventure-veor.json", HERE)) == CHECK, "L18 changed")
    return [sha(Path(__file__).read_bytes()), prior.stamp(), HERE, CHECK]


def waiting(g, p):
    return [
        q.i
        for q in g.party
        if q is not p
        and q.active
        and q.awake
        and not q.flying
        and not q.h.climbing
        and not q.climbing
        and not q.h.running
        and q.pos[2] == 85
        and g.sight(p, q, 60)
    ]


def transfer(g, p, previous, logs):
    _, start = previous
    if not (
        g.knot
        and g.line == p.i
        and p.active
        and p.awake
        and p.path > start
        and 0 < p.pos[2] < 85
        and not p.flying
        and not p.floating
        and not p.climbing
        and not p.ran
    ):
        return
    if any(row[1] == p.i for row in logs):
        return
    contacts = waiting(g, p)
    if not contacts:
        return
    check = p.h.entry.seat.actor["Athletics"]
    before = (p.path, p.pos, p.main, p.bonus, g.turn, g.tick)
    value = g.rng.source.number(f"line-shift/{p.i}", 20)
    passed = max(value, check.floor) + check.modifier >= 12
    if passed:
        p.climbing = True
        g.line = None
    require(
        before == (p.path, p.pos, p.main, p.bonus, g.turn, g.tick),
        "extra movement or time",
    )
    logs.append(
        [
            g.turn,
            p.i,
            value,
            check.modifier,
            check.floor,
            int(passed),
            contacts,
            start,
            p.path,
            [*p.pos],
        ]
    )


def try_case(args, order):
    notes = defaultdict(list)

    def witness(g, event, p=None, previous=None):
        if event == "move":
            transfer(g, p, previous, notes[g.condition])

    number = prior.Stream.number

    def paired(dice, key, n):
        if key.startswith("exit-check/"):
            _, u, i = key.split("/")
            key = prior.address(int(u), int(i))
        return number(dice, key, n)

    with patch.object(prior.Stream, "number", paired):
        episode = trial.walk(*args, order, "attempt", trace=witness)
    return [episode, notes]


def one(cfg, j):
    result = []
    for header, args in trial.inputs(cfg, j):
        cases = [try_case(args, "original")]
        slips = cases[0][0][3]
        if any(v[2] and v[0] != v[1] for v in slips.values()):
            cases.append(try_case(args, "carrier"))
        else:
            cases.append(cases[0])
        result.append([header, cases])
    return [trial.T.pilot.draws()[j][0], result]


def begin(src, out, n):
    require(
        1 <= n <= 16
        and not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    out.mkdir()
    (out / "inputs.txt").write_bytes(encode(stamp()))
    jobs = [
        Job(
            str(i),
            [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
            timeout=2600,
        )
        for i in range(n)
    ]
    errors = [
        t.stderr.decode()[-1449:]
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
        cfg = trial.T.core.bridge.setup(src)
        for j in range(int(sys.argv[4]), 572, n):
            (out / f"{j}.json").write_bytes(encode(one(cfg, j)))
