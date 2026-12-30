"""An intervention defined before the roll. Do not use the die to choose the controller."""

import json
import sys
import time
import zlib
from pathlib import Path

import cohorts as c
import decisions
import replay
import scene

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode


class Once(scene.Monitor):
    def __init__(self, build, usual, exception):
        super().__init__(build, usual, (), False)
        self.exception = exception
        self.flipped = False
        self.selected = {}
        self.at_entry = {}
        require(
            self.tables[usual]._replace(respond=True)
            == self.tables[exception]._replace(respond=True),
            "different weapons",
        )

    def open(self, name):
        if name in ("trail", "den"):
            self.flipped = False
        # If the fort is reassembled, reproduce its prefix including the
        # intervention. A road intervention, if any, has already been spent.
        self.flipped = self.at_entry.setdefault(name, self.flipped)
        return super().open(name)

    def plan(self, scene, menu):
        self.windows += 1
        planned = decisions.decide(menu, self.tables[self.mode])
        if not self.flipped:
            other = decisions.decide(menu, self.tables[self.exception])
            if planned != other:
                require(planned.physical != other.physical, "not an alternative action")
                self.flipped = True
                planned = other
                self.selected[scene] = len(self.paths[self.mode][scene])
        return planned, {self.mode: planned}


def sample(case, job, grid, build, usual, exception, rep):
    obs = Once(build, usual, exception)
    raw, v, mark = replay.drive(case, job, grid, obs, rep)
    record = replay.pack(obs, raw, v, mark)[usual]
    summary = [*record[:4], replay.stats(record[4], rep)]
    rooms = replay.first_records(obs)
    sides = [(room, obs.selected[n]) for room, n in rooms.items() if n in obs.selected]
    require(len(sides) <= 1, "changed two decisions")
    witness = None
    if sides:
        name, i = sides[0]
        actions = dict(record[4])[name]
        (time_, _, key, pos, _menu, state), intent = actions[i]
        next_turn = []
        for (tick, _, op, origin, view, detail), choice in actions[i + 1 :]:
            if op == "approach" or not choice:
                continue
            next_turn.append(
                [
                    tick,
                    op,
                    origin,
                    view.hand,
                    choice,
                    detail["roll"],
                    detail["faces"],
                    detail["face"],
                    detail["targetHP"],
                    detail["after"][14],
                ]
            )
            if len(next_turn) == 3:
                break
        witness = [
            name,
            i,
            time_,
            key,
            pos,
            intent,
            state["faces"],
            state["face"],
            state["after"][14],
            next_turn,
        ]
    return summary, witness


def run(task):
    i, build, grid, path = task
    start = time.process_time()
    case = c.dex.pilot.draws()[i]
    jobs = replay.loadouts(case, build)
    results = {}
    for usual, exception in [("passive", "protect"), ("protect", "passive")]:
        arm = []
        for rep in [-1, *range(8)]:
            row, why = sample(case, jobs[usual], grid, build, usual, exception, rep)
            arm.append([rep, row, why])
            if rep == 0 and not row[2][3]:
                break
            if rep > 0:
                require(row[2][:4] == arm[1][1][2][:4] and row[3] == arm[1][1][3], "changed road")
        results[usual] = arm
    block = encode(results)
    (path / f"{i}-{build}-{grid}.z").write_bytes(zlib.compress(block, 3))
    return i, build, grid, digest(results), time.process_time() - start


def compare(raw, paired):
    by = {rep: (view, choices) for rep, view, choices in raw[2]}
    for usual, branch in paired.items():
        other = "protect" if usual == "passive" else "passive"
        for rep, row, witness in branch:
            view, pairs = by.get(rep, ({}, {}))
            # After a different arrival, the other parent may be missing
            # at a later station. The road decision still has one witness.
            if not witness:
                require(view[usual] == row, "a silent intervention changed the history")
                continue
            key = "passive/protect"
            reference = pairs[key] if key in pairs else by[0][1][key]
            kind, at, quiet = reference
            if rep > 0 and by[0][1][key][0] == "choice" and by[0][1][key][1][0] == "trail":
                kind, at, quiet = by[0][1][key]
            require(kind == "choice" and not quiet, "different pre-intervention facts")
            side = at[7 if other == "passive" else 8]
            require(
                witness[:9]
                == [at[0], at[2], at[3], at[4], at[5], side[0], side[1], side[2], side[5]],
                "not the same swing",
            )


def batch(src, base, folder):
    c.protect(folder)
    c.decks(src)
    folder.mkdir()
    jobs = [
        (i, b, g, folder) for i in c.JOBS for b in ("dex", "str") for g in ("square", "alternating")
    ]
    with c.pool() as runners:
        rows, seconds = c.measure(runners, run, jobs, "one-choice")
    record = {"rows": rows, "seconds": seconds, "rankEligible": False}
    (folder / "result.json").write_bytes(encode(record))
    verify(base, folder)
    print("controlled", len(rows), seconds, flush=True)


def verify(base, folder):
    record = json.loads((folder / "result.json").read_bytes())
    for i, b, g, stamp, _ in record["rows"]:
        name = f"{i}-{b}-{g}.z"
        raw = json.loads(zlib.decompress((base / name).read_bytes()))
        paired = json.loads(zlib.decompress((folder / name).read_bytes()))
        require(digest(paired) == stamp, "shifted intervention")
        compare(raw, paired)


if __name__ == "__main__":
    batch(*map(Path, sys.argv[1:]))
