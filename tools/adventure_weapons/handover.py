"""Benchmark copying a settled patrol against repeating it. Each fort sees a private mutable party."""

import shutil
import sys
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import hot

from strength.adventure.chain_catalog import require
from strength.adventure.watch_trail import TRACK


class Compact:
    def __init__(self, repeat):
        require(repeat, "wrong comparison")
        self.saved = None
        self.restored = 0

    def play(self, case, job, grid, ob, rep):
        if rep < 0:
            return hot.r.drive(case, job, grid, ob, rep)
        mission = hot.r.trial.day.play.play
        original = mission.field

        def enter(*args, register, method):
            key = (*args, method, ob.build, ob.mode)
            if self.saved is None:
                answer = original(*args, register=register, method=method)
                if not answer[1] or not answer[1].ready:
                    return answer
                require(
                    len(register) == 1 and [x[0] for x in ob.records] == ["trail"],
                    "unexpected journey",
                )
                ground = answer[0].floor
                require(type(ground) is frozenset and ground == TRACK, "unknown path")
                # Nothing consumes the original: every borrower gets a copy, even
                # the very first one. Only the immutable tiles and lean map are shared.
                self.saved = (
                    key,
                    answer,
                    register[0],
                    ob.records[0],
                    ob.paths[ob.mode][0],
                )
            else:
                before, answer, stamp, history, plan = self.saved
                require(
                    key == before and all(t == stamp for t in register),
                    "changed plan or trip",
                )
                register.append(deepcopy(stamp))
                ob.records.append(history)
                ob.paths[ob.mode].append(plan)
                self.restored += 1
            floor = answer[0].floor
            return deepcopy(answer, {id(floor): floor})

        with patch.object(mission, "field", enter):
            return hot.r.drive(case, job, grid, ob, rep)


def start(src, reference, archive, target, method):
    hot.c.protect(target)
    require(method in ("compact", "fresh"), "unsupported checkpoint")
    # The two alternatives use the same precomputed party, read before
    # the timing begins. No dependent child is accepted without verification.
    shutil.copytree(archive, target / "parent")
    factory = Compact if method == "compact" else lambda _: hot_entry(False)
    with patch.object(hot, "Passage", factory):
        hot.batch(src, reference, target, "hybrid")


hot_entry = hot.Passage
if __name__ == "__main__":
    start(*map(Path, sys.argv[1:5]), sys.argv[5])
