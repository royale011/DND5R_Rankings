"""Paired alternative to finishing the entire approach before checking."""

import json
import sys
from copy import deepcopy
from pathlib import Path

from .chain_catalog import require
from .egress_option import Steps, Watch
from .egress_trials import (
    CUES,
    KEYS,
    Brief,
    basecases,
    boards,
    people,
    readout,
    replay,
    trace,
)
from .station_trials import dispatch

OPTIONS = {
    "floor": Steps(inspect=False),
    "look": Steps(),
    "healOnly": Steps(ranged=True),
    "wait": Steps(watch=True),
    "openLook": Steps(exposed=True),
    "openWait": Steps(exposed=True, watch=True),
    "highLook": Steps(80, "safe", watch=True),
    "lowLook": Steps(75, "safe", watch=True),
    "checkLook": Steps(80, "safe", "regular", watch=True),
    "openHigh": Steps(80, "safe", "regular", exposed=True, watch=True),
}
EXTRA = ("sighted", "watchDown", "height", "fromWell", "watchRounds")


def replay_choices(game, pre, observations):
    base = deepcopy(game)
    base.again = []
    base.waiting = False
    replay(base, pre)
    require(base.waiting, "missing posting")
    first, second = observations
    i, j = first[-3] - 1, first[-2] - 1
    require(i != j and i >= 0 and j >= 0 and first[-3:] == second[-3:], "unmatched volunteer")
    fixed = [base.shaft, base.mouth, *[x for p in base.party for x in (p.card, p.profile, p.h, p.aid)]]
    output = []
    for cue in CUES:
        arms = []
        for name, settings in OPTIONS.items():
            q = deepcopy(base, {id(obj): obj for obj in fixed})
            q.used_before = len(q.party[j].used)
            q.response = cue
            q.rule_set = settings
            value, events = trace(q, "ordinary", Brief(), q.hero, i, j, 1, "signal")
            v = readout(q, value, q.used_before)
            require(len(v) == len(KEYS), "unexpected layout")
            log = [q.diary, events] if name in ("wait", "highLook", "openHigh") and q.diary else []
            arms.append([v + [q.exit[x] for x in EXTRA], log])
        output.append(arms)
    return [pre, i, j, output]


def work(args):
    study = args[0]
    *folders, health, books, source, out = map(Path, args[1:-2])
    i, n = map(int, args[-2:])
    jobs, opts, _, price = people.load(folders, health, books)
    maps, _ = boards()
    cases = {x[0]: x for x in basecases("six") + basecases("four")}
    samples = json.loads(source.read_bytes())
    if study == "pilot":
        samples = samples[::71]
    else:
        require(study == "all", "unknown sample")
    rows = []
    for seed, k, m, records in samples[i::n]:
        if m not in maps:
            continue
        team, hero = people.crew(cases[seed], opts)
        team[hero] = jobs[k]
        g = Watch(tuple(team), price, m, seed, maps[m], hero, "ordinary")
        g.cautious = True
        g.enter()
        try:
            rows.append([seed, k, m, [replay_choices(g, pre, prior) for pre, *prior in records]])
        except Exception as error:
            raise ValueError((seed, k, m, str(error))) from error
    (out / f"{i}.json").write_text(json.dumps(rows, separators=(",", ":")))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("egress_choice", sys.argv[1:-1], int(sys.argv[-1]))
