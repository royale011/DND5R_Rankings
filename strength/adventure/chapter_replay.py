"""Replicated paired L28 starts on separate physical cores. Outputs contain no ranking fields."""

import json
import sys
from collections import Counter
from dataclasses import replace
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from .chain_catalog import require
from .chapter_hands import helpers, load
from .ironrot_paths import build
from .landro_return import Opening, Stream, replay, weights
from .validation import digest

PROFILES = "a85d03f3b3967265a5e5c308317cc8e76ccd972b49f523e892b550c9ca0adefb"
BATCHES = (130971, 130973)
STARTS = 128
PRIMARY = Opening()
CONDITIONS = {
    "shared": PRIMARY,
    "handoff": replace(PRIMARY, reuse=True),
    "fixedCarrier": replace(PRIMARY, recover=False),
    "unwarned": replace(PRIMARY, warned=False),
    "onlyWall": replace(PRIMARY, anchor=False),
    "queue": replace(PRIMARY, descent="queue"),
    "longShaft": PRIMARY,
    "lastTurn": replace(PRIMARY, turns=10),
    "noVolley": replace(PRIMARY, exposure=0),
    "fragile": replace(PRIMARY, health=25),
    "noSlots": replace(PRIMARY, exhausted=True),
    "crystal": replace(PRIMARY, discover=True),
    "flight": replace(PRIMARY, boost=True),
    "feather": replace(PRIMARY, descent="feather"),
    "ring": replace(PRIMARY, descent="feather", ring_window=True),
    "reserve": replace(PRIMARY, descent="feather", ring_window=True, reserve=True),
    "spentLives": replace(PRIMARY, used_lives=9),
    "jump": replace(PRIMARY, descent="drop"),
    "jetFirst": replace(PRIMARY, jet="lead"),
    "jetLine": replace(PRIMARY, jet="all"),
    "jetFall": replace(PRIMARY, jet="all", shock=True),
}


def jobs(data):
    standard = helpers()
    for key, choices in sorted(data.items()):
        for anchor in ("Ref", "Bard"):
            others = data[anchor, "replacement" if anchor == "Ref" else "base", "", 13]
            yield (key[0], key[1], key[2], anchor), weights(choices), standard, weights(others)


def play(task, paths, starts=STARTS):
    key, cards, npc, last = task
    totals = []
    for batch in BATCHES:
        stats = {label: Counter() for label in CONDITIONS}
        for n in range(starts):
            seed = batch * 10000 + n
            rng = Stream(seed)
            team = (rng.hand(cards, 0), *npc, rng.hand(last, 3))
            seen = {}
            for label, arm in CONDITIONS.items():
                top = "100" if label == "longShaft" else "85"
                # Skip a control only if no part of its decision path can differ.
                if (
                    label == "flight"
                    and not any(h.knows("Fly") and any(h.slots[5:]) for h in team)
                    or label == "feather"
                    and not any(h.knows("Feather Fall") for h in team)
                ):
                    result = seen["shared"]
                else:
                    result = replay(team, paths[top], arm, seed)
                require(
                    0 <= result["allOut"] <= result["rodOut"] <= result["collected"] <= result["trigger"] <= 1
                    and result["outside"] + result["down"] <= 4,
                    "invalid recovery",
                )
                seen[label] = result
                stats[label].update(result)
        totals.append((batch, stats))
    return key, totals


def execute(hands, body, casts, cards, out, workers):
    require(1 <= workers <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external work only")
    out.mkdir()
    data = load(hands, body, casts, cards, PROFILES)
    paths, decision = build()
    # Both routes have at most one diagonal. Pool identical geometry only
    # after each mode has been fully measured and independently audited.
    if not decision["quarantined"]:
        require(paths["square"] == paths["alternating"], "run distinct head routes separately")
    expected = [list(x[0]) for x in jobs(data)]
    group = []
    for w in range(workers):
        group.append(
            Job(
                str(w),
                (
                    sys.executable,
                    "-B",
                    "-m",
                    "strength.adventure.chapter_replay",
                    "part",
                    str(hands),
                    str(body),
                    str(casts),
                    str(cards),
                    str(out),
                    str(w),
                    str(workers),
                ),
                timeout=1800,
            )
        )
    for r in run_jobs(group, workers):
        require(r.exitcode == 0, str(r.stderr[-750:]))
        print(r.key, "ready", flush=True)
    all_rows = sorted(r for i in range(workers) for r in json.loads((out / f"{i}.json").read_bytes()))
    require([row[0] for row in all_rows] == sorted(expected), "incomplete report")
    (out / "summary.json").write_text(
        json.dumps(all_rows, ensure_ascii=False, separators=(",", ":")), encoding="utf8"
    )
    print(len(all_rows), digest(all_rows))


def worker(args):
    hands, body, casts, cards, out = map(Path, args[:5])
    i, n = map(int, args[5:])
    parties = load(hands, body, casts, cards, PROFILES)
    paths, selection = build()
    work = list(jobs(parties))[i::n]
    values = [play(t, paths[selection["primary"]]) for t in work]
    (out / f"{i}.json").write_text(json.dumps(values), encoding="utf8")


if __name__ == "__main__":
    if sys.argv[1] == "part":
        worker(sys.argv[2:])
    else:
        execute(*map(Path, sys.argv[1:6]), int(sys.argv[6]))
