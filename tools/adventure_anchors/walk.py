"""Optional Linux/CPython pilot. Read a bounded graph, never the live game or its hidden actors."""

import ctypes as ct
import subprocess
import sys
import tempfile
from array import array
from collections import Counter
from contextlib import ExitStack, contextmanager
from functools import lru_cache
from itertools import pairwise
from math import ceil
from pathlib import Path
from unittest.mock import patch

from strength.adventure import afterguard_path as returning
from strength.adventure import fort_map as grid
from strength.adventure import sortie_board as board
from strength.adventure.chain_catalog import require
from strength.adventure.grid_policy import MODES, consistent

I = ct.c_int
P = ct.POINTER(I)
old_step = grid.shortest
old_rescue = returning.find


def compile_library():
    require(ct.sizeof(I) == array("i").itemsize == 4, "32-bit cells")
    with tempfile.TemporaryDirectory(prefix="dnd-walk-", dir="/tmp") as work:
        target = Path(work) / "motion.so"
        subprocess.run(
            [
                "g++",
                "-O3",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-std=c++17",
                "-shared",
                "-fPIC",
                str(Path(__file__).with_name("walk.cpp")),
                "-o",
                str(target),
            ],
            check=True,
            timeout=60,
        )
        lib = ct.CDLL(str(target))
        for method, n in ((lib.route5, 8), (lib.rescue5, 6)):
            method.argtypes = [I, P, P, *([I] * n), P, I]
            method.restype = I
        return lib


@lru_cache(24)
def graph(floor, width):
    points = sorted(floor)
    ix = {pt: i for i, pt in enumerate(points)}
    data = array("i")
    for x, y in points:
        require(type(x) is int and type(y) is int and max(abs(x), abs(y)) < 4096, "unreviewed map")
        r = [x, y] + [ix.get(t, -1) for t in grid.cells((x, y), width)]
        r.extend([-1] * (6 - len(r)))
        for dest, diag, rough, swept in grid.neighbours((x, y), width, floor):
            require(len(swept) <= 6, "unreviewed footprint")
            r.extend(
                [
                    ix[dest],
                    int(diag),
                    int(rough),
                    int(width == 1 and board.path((x, y), dest, floor) is not None),
                ]
            )
            r.extend(ix[t] for t in swept)
            r.extend([-1] * (6 - len(swept)))
        require(len(r) <= 86, "unexpected neighbour count")
        data.extend(r + [-1] * (86 - len(r)))
    return ix, points, (I * len(data)).from_buffer(data)


class Walk:
    def __init__(self, lib, compare=False):
        self.lib = lib
        self.compare = compare
        self.counters = Counter()
        self.plan = lru_cache(100000)(self.plan)
        self.search = lru_cache(32768)(self.search)

    def check(self, k, answer, slow):
        if self.compare:
            consistent(answer == slow(), "native route mismatch: rerun whole batch with reference")
            self.counters["checked"] += 1
        self.counters[k] += 1
        return answer

    def use_reference(self, slow):
        self.counters["fallback"] += 1
        return slow()

    def plan(
        self,
        mode,
        origin,
        n,
        goal,
        m,
        reach,
        blocked=(),
        stop=(),
        carry=0,
        limit=240,
        *,
        floor=grid.FLOOR,
    ):
        def slow():
            return old_step(
                mode, origin, n, goal, m, reach, blocked, stop, carry, limit, floor=floor
            )

        if not (
            mode in MODES
            and isinstance(floor, frozenset)
            and len(floor) <= 2048
            and n in (1, 2)
            and m in (1, 2)
            and carry in (0, 1)
            and origin in floor
            and goal in floor
            and type(reach) is int
            and 0 <= reach <= 500
            and type(limit) is int
            and 0 <= limit <= 2000
            and type(n) is int
            and type(m) is int
            and isinstance(carry, int)
        ):
            return self.use_reference(slow)
        ix, pts, layout = graph(floor, n)
        flags = (I * len(pts))()
        for t in (*blocked, *grid.cells(goal, m)):
            if t in ix:
                flags[ix[t]] = 1
        for t in stop:
            if t in ix:
                flags[ix[t]] |= 2
        output = (I * 402)()
        size = self.lib.route5(
            len(pts),
            layout,
            flags,
            ix[origin],
            n,
            ix[goal],
            m,
            reach,
            int(mode == "alternating"),
            carry,
            limit,
            output,
            len(output),
        )
        if size < 0:
            return self.use_reference(slow)
        answer = None
        if size:
            path = tuple(pts[q] for q in output[:size])
            paid, phase = grid.travel(mode, path, n, carry, floor=floor)
            consistent(
                path[0] == origin
                and paid <= limit
                and grid.between(mode, path[-1], n, goal, m) <= reach,
                "unexpected destination",
            )
            answer = (path, paid, phase)
        return self.check("planned", answer, slow)

    def search(self, mode, floor, start, speed, prone, occupied, goal, exact=False):
        def slow():
            return old_rescue(mode, floor, start, speed, prone, occupied, goal, exact)

        if not (
            mode in MODES
            and type(speed) is int
            and 5 <= speed <= 120
            and isinstance(floor, frozenset)
            and len(floor) <= 2048
            and start in floor
            and goal in floor
            and type(exact) is bool
        ):
            return self.use_reference(slow)
        ix, pts, layout = graph(floor, 1)
        flags = (I * len(pts))()
        for t in occupied:
            if t in ix:
                flags[ix[t]] = 2
        # The same sight predicate decides which unoccupied squares are legal.
        x, y = goal
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                t = (x + i, y + j)
                if (
                    t in ix
                    and not flags[ix[t]]
                    and (t == goal if exact else board.sight(mode, t, 1, goal, 1, 5, floor))
                ):
                    flags[ix[t]] = 4
        if flags[ix[start]] & 4:
            return self.check("restored", returning.Trip(0, 0, start), slow)
        rise = ceil(speed / 2) if prone else 0
        out = (I * 4096)()
        size = self.lib.rescue5(
            len(pts),
            layout,
            flags,
            ix[start],
            ix[goal],
            int(exact),
            speed,
            rise,
            int(mode == "alternating"),
            out,
            len(out),
        )
        if size < 0:
            return self.use_reference(slow)
        if size == 0:
            return self.check("restored", None, slow)
        route = [pts[i] for i in out[:size]]
        consistent(route[0] == start and flags[ix[route[-1]]] & 4, "invalid rescue")
        paid = 0
        turn = 0
        part = [start]
        for a, b in pairwise(route + [route[-1]]):
            if a != b:
                consistent(
                    returning.feet(mode, a, b) == 5
                    and board.path(a, b, floor) is not None
                    and (b != goal or exact),
                    "blocked",
                )
                part.append(b)
            else:
                used, _ = grid.travel(mode, part, floor=floor)
                consistent(
                    used + (rise if turn == 0 else 0) <= speed and a not in occupied,
                    "illegal end of turn",
                )
                part = [b]
                turn += 1
                paid += used
        consistent(returning.feet(mode, route[-1], goal) <= 5, "cannot reach casualty")
        return self.check("restored", returning.Trip(turn, paid, route[-1]), slow)

    @contextmanager
    def install(self):
        # Private process, before starting its queue. Imported references need
        # the same hook as calls through the module. Restore them on exit.
        with ExitStack() as stack:
            for module in list(sys.modules.values()):
                if not getattr(module, "__name__", "").startswith("strength.adventure."):
                    continue
                for name, ref in list(vars(module).items()):
                    if ref is old_step or ref is old_rescue:
                        stack.enter_context(
                            patch.object(
                                module, name, self.plan if ref is old_step else self.search
                            )
                        )
            yield self
