"""Same intent to help an ally. What if a free hand always draws the more accurate blade?"""

import json
import lzma
import sys
from pathlib import Path

import cohorts as c
import decisions as d
import hot
import replay
import scene
import tally

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode

TAPE = "precision.jsonl.xz"


class Cautious(scene.Monitor):
    def __init__(self):
        super().__init__("dex", "protect", (), False)
        self.first = None

    def plan(self, i, menu):
        planned, _ = super().plan(i, menu)
        if planned is not None and planned.weapon == d.LONG:
            best = d.decide(
                menu,
                self.tables["protect"],
                [
                    (q, w, h)
                    for q, w, h in d.candidates(menu)
                    if q.name == planned.target and w == d.SHORT
                ],
            )
            if best:
                require(
                    best.equip == planned.equip == "draw"
                    and scene.SHORT_TOOL.hit - scene.ONE_HAND.hit == 5,
                    "not a choice between two blades",
                )
                if self.first is None:
                    self.first = [
                        self.records[i][0],
                        len(self.paths[self.mode][i]),
                        planned,
                        best,
                    ]
                planned = best
        return planned, {self.mode: planned}


def earliest(tape):
    # Independently test the complete menu receipt. The prospect of the
    # change, not whether either weapon would hit, determines reuse.
    for section, events in enumerate(tape):
        for i, (menu, _, move, _) in enumerate(events):
            if move and move[1:3] == [d.LONG, "draw"] and d.SHORT not in menu[10]:
                require(not menu[1] and not menu[7], "blade not available")
                return [section, i, move]
    return None


def worker(task):
    i, g, src, stamp = task
    case = c.dex.pilot.draws()[i]
    ident = [i, "dex", g, case[0], case[1].index(0)]
    parent = hot.restore(src / hot.name(i, "dex", g), stamp, ident)
    job = replay.loadouts(case, "dex")["protect"]
    out = []
    for rep in [-1, *range(8)]:
        watch = Cautious()
        raw, values, entry = replay.drive(case, job, g, watch, rep)
        result = replay.pack(watch, raw, values, entry)["protect"]
        measured = [*result[:4], replay.stats(result[4], rep)]
        observation = None
        if rep in parent:
            summary, events = parent[rep]
            early = earliest(events)
            if early is None:
                require(
                    watch.first is None and encode(measured) == encode(summary),
                    "bad early exclusion",
                )
            else:
                s, n, move = early
                require(
                    watch.first
                    and encode(watch.first[:3])
                    == encode([watch.records[s][0], n, move]),
                    "wrong crossing",
                )
                action = watch.records[s][2][n][5]
                observation = [*watch.first, action["face"]]
        out.append([rep, values, digest(measured), observation])
        if rep == 0 and not values[3]:
            break
        if rep > 0:
            require(out[1][1][:4] == values[:4], "new patrol")
    return i, g, case[0], out


def batch(roles, base, src, dst):
    c.protect(dst)
    require(not dst.exists(), "keep prior results")
    c.decks(roles)
    parent = hot.receipt(src)
    require(
        parent["method"] == "parent" and hot.version() == parent["version"],
        "changed setup",
    )
    hot.verify(parent, src, base)
    tasks = [(i, g, src, stamp) for i, b, g, *_, stamp in parent["rows"] if b == "dex"]
    require(len(tasks) == 1144, "partial plan")
    with c.pool() as workers:
        rows, seconds = c.measure(workers, worker, tasks, "precision")
    with lzma.open(dst, "wb", preset=3) as f:
        for row in rows:
            f.write(encode(row) + b"\n")
    print("verified", digest(rows), seconds, flush=True)


def counts(file):
    out = tally.storage()
    with lzma.open(file) as f:
        for expected, line in zip(
            ((i, g) for i in c.JOBS for g in sorted(tally.GRIDS)), f, strict=True
        ):
            i, g, seed, rows = json.loads(line)
            require(
                (i, g) == expected and seed == c.dex.pilot.draws()[i][0],
                "different opening",
            )
            totals = tally.readback([(rep, values) for rep, values, *_ in rows])
            out[g]["sample"]["all"].update(totals)
            out[g]["sample"][str(i // 286)].update(totals)
            for rep, _values, _, fork in rows[:2]:
                if fork:
                    _stage, _n, before, after, face = fork
                    require(
                        before[0] == after[0]
                        and before[1:3] == [d.LONG, "draw"]
                        and after[1:3] == [d.SHORT, "draw"],
                        "other fork",
                    )
                    out[g]["starts"]["road" if rep == 0 else "giant"].update(
                        changed=1, missed=int(not face[1])
                    )
    return out


if __name__ == "__main__":
    batch(*map(Path, sys.argv[1:]))
