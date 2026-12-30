"""Office-only pressure controls: continue resolving every participant after the door falls."""

import json
import sys
from collections import Counter
from dataclasses import replace
from pathlib import Path

from . import station_lines as lines
from .chain_catalog import require
from .militia_replay import tape
from .rescue_targets import Ruling
from .station_events import Station
from .station_grid import build
from .station_hall import Battle, Siege, round_, sequence
from .station_trials import dispatch

SEEDS = (621253, 621283)
SIZE = 4096
TURNS = (1, 2, 3, 4, 5, 6, 8, 10)
PLANS = {
    "fixed": Siege(),
    "mobile": Siege(),
    "entered": Siege(),
    "squeeze": Siege(width=5),
    "noAdvance": Siege(),
    "instant": Siege(ruling=Ruling.INSTANT),
    "single": Siege(hp=40, width=5),
    "massive": Siege(hp=120),
    "hammer": Siege(attack="hammers"),
    "passage": Siege(width=5, attack="passage"),
    "narrow": Siege(width=5),
    "noCover": Siege(cover=False),
    "noReply": Siege(reply=False),
}


def templates():
    data, pick = build()
    panels, move = lines.build()
    blocked = {**pick["quarantined"], **move["quarantined"]}
    require("alternating" not in blocked, "unverified alternative")
    views = {
        k: {key: [lines.View(rows, j) for j in range(32)] for key, rows in r.items()}
        for k, r in panels.items()
        if k not in blocked
    }
    return {k: (data[k]["55"], v) for k, v in views.items()}, {
        "primary": "alternating" if blocked else "square",
        "quarantined": blocked,
    }


class Office(Battle):
    def __init__(self, table, plan, dice, trace=False):
        self.plan = plan
        self.width = PLANS[plan].width
        self.position = 0
        self.advanced = 0
        self.cost = 0
        self.rows = table[1]
        super().__init__(table[0], PLANS[plan], dice, self.current(), Station(PLANS[plan].ruling), trace)

    def current(self):
        return self.rows[f"{self.advanced}-{self.width}"][self.position]

    def guard_turn(self, i):
        super().guard_turn(i)
        if (
            self.guards[i].hp
            and not self.gate.blocked
            and self.plan != "fixed"
            and not self.position >> i & 1
        ):
            # Up to 15 ft, after standing and returning fire, on their own turn.
            self.position |= 1 << i
            self.targets = self.current()
            self.note("relocate", i)

    def assault(self, interdict=None):
        if not self.siege_hp:
            self.turn += 1  # death-save event keys still advance
            return
        if not self.gate.blocked and self.plan not in ("fixed", "noAdvance"):
            if self.plan in ("entered", "squeeze") and self.position == 31:
                self.advanced = 2
                self.cost = 25 + 5 * int(self.width == 5)
                self.policy = replace(self.policy, cover=False)
            else:
                self.advanced = 1
                self.cost = 10
            self.targets = self.current()
        super().assault(interdict)

    def snapshot(self):
        v = self.result()
        v.update(
            {
                "moved": self.position.bit_count(),
                "shift": int(self.advanced > 0),
                "entered": int(self.advanced == 2),
                "feet": self.cost,
                "alreadyThrough": int(self.opened_by_spell),
                "firstHammer": int(self.gate.method == "hammer1"),
                "secondHammer": int(self.gate.method == "hammer2"),
                "spell": int(self.gate.method == "shatter"),
                "confirmed": int(bool(self.guards[0].hp and any(p.hp for p in self.guards[1:]))),
                "stillUncertain": int(self.guards[0].dying),
            }
        )
        return v


def study(table, label, seed, n=SIZE):
    counts = {x: Counter() for x in TURNS}
    for j in range(n):
        d = tape(seed * 10000 + j)
        g = Office(table, label, d)
        order = sequence(d)
        for r in range(1, max(TURNS) + 1):
            round_(g, order)
            if r in counts:
                counts[r].update(g.snapshot())
    return counts


def shard(args):
    out, i, n = args
    tbl, _ = templates()
    runs = [(grid, label, seed) for grid in tbl for label in PLANS for seed in SEEDS]
    values = [
        (grid, label, seed, study(tbl[grid], label, seed)) for grid, label, seed in runs[int(i) :: int(n)]
    ]
    (Path(out) / (i + ".json")).write_text(json.dumps(values), encoding="utf8")


if __name__ == "__main__":
    if sys.argv[1] == "part":
        shard(sys.argv[2:])
    else:
        dispatch("station_pressure", sys.argv[1:-1], int(sys.argv[-1]))
