"""Compare full routes and rescues on fixed and alternating grids, including blocked corners."""

import random
import sys
from collections import Counter
from pathlib import Path

import walk

from strength.adventure import fort_map as world
from strength.adventure import sortie_board
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.storage import ROOT


def run(engine=None, repeats=256):
    engine = engine or walk.Walk(walk.compile_library(), True)
    require(engine.compare, "independent comparison required")
    rng = random.Random(7777)
    answers = []
    counts = Counter()
    for floor in (
        world.FLOOR,
        sortie_board.layout(world.FLOOR, True),
        sortie_board.layout(world.FLOOR, False),
    ):
        board = sorted(floor)
        for i in range(repeats):
            p, q, *others = rng.sample(board, 17)
            n = 1 + i % 2
            m = 1 + (i // 2) % 2
            for mode in walk.MODES:
                r = engine.plan(
                    mode,
                    p,
                    n,
                    q,
                    m,
                    (0, 5, 10, 20)[i % 4],
                    tuple(others[:9]),
                    tuple(others[9:]),
                    int(i % 5 == 1),
                    [75, 155, 240][i % 3],
                    floor=floor,
                )
                answers.append(r)
                counts["path" if r else "noPath"] += 1
                if i % 6:
                    continue
                for forced in (False, True):
                    r = engine.search(
                        mode,
                        floor,
                        p,
                        (10, 20, 30, 35, 45)[i % 5],
                        i % 4 == 0,
                        frozenset(others if forced else others + [q]),
                        q,
                        forced,
                    )
                    answers.append(r)
                    counts["recover" if r else "noRecovery"] += 1
    require(
        engine.counters["checked"] == len(answers) and not engine.counters["fallback"], "unverified"
    )
    return {
        "cases": len(answers),
        "counts": dict(counts),
        "result": digest(answers),
        "rankEligible": False,
    }


if __name__ == "__main__":
    dst = Path(sys.argv[1])
    require(not dst.exists() and not dst.resolve().is_relative_to(ROOT.resolve()), "outside")
    data = run()
    dst.write_bytes(encode(data))
    print(data, flush=True)
