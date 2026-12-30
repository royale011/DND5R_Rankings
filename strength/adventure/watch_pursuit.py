"""An independent replay with contact loss, ammunition and tower congestion handled in play."""

import sys

from .fort_map import between, cells, shortest
from .fort_units import ROOF
from .station_trials import dispatch
from .watch_support import Defence, work


class Pursuit(Defence):
    def arrivals(self, p):
        # A paid descent ending at a blocked S4 exit needn't leave a
        # Medium combatant off-map. Place it on the tower side of the door.
        if (
            p.size == 1
            and p.entry_delay == 0
            and (-4, 3) in (used := {q for t in self.present() for q in t.tiles})
        ) and (-5, 3) not in used:
            self.floor = self.floor | {(-5, 3)}
            p.pos = (-5, 3)
            p.rushed = False
            p.in_transit = False
            p.active = True
            self.pending.remove(p.i)
            p.arrival = (False, False, p.speed)
            self.record["insideTower"] += 1
            self.note("exit-blocked", p.i, p.pos)
            return True
        return super().arrivals(p)

    def inspect_gate(self, p):
        # Approach the last known doorway from this side. Do not query
        # a hidden target's coordinate in order to select a direction.
        if not p.can_move or not p.move:
            return
        occupied = tuple(sorted(t for q in self.present() if q is not p for t in q.tiles))
        obstacles = tuple(
            sorted(t for q in self.present() if bool(p.card) != bool(q.card) and q.awake for t in q.tiles)
        )
        for loc in ((0, -3), (1, -1), (0, 2)) if p.pos[1] < 0 else ((0, 3), (0, 0), (0, -3)):
            if between(self.mode, p.pos, p.size, loc, 1) <= 5:
                continue
            path = shortest(
                self.mode,
                p.pos,
                p.size,
                loc,
                1,
                5,
                obstacles,
                occupied,
                p.parity,
                self.path_limit,
                floor=self.floor,
            )
            if path and self.walk(p, path):
                self.record["searched"] += 1
                return
            if not p.can_move:
                return

    def rejoin(self, p):
        targets = self.order_targets(p)
        if targets and not p.stock["ammo"] and self.dist(p, targets[0]) > p.reach:
            self.walk(p, self.route(p, targets[0], p.reach))
            self.record["emptyQuiver"] += 1
        elif not targets:
            self.inspect_gate(p)

    def mage(self, p):
        if not self.target(p, 120):
            self.inspect_gate(p)
        if p.awake:
            super().mage(p)

    def approach(self, p, seek):
        if p.i == ROOF[0] and not self.target(p):
            self.inspect_gate(p)
            # A reachable, visible threshold on the original approach.
            if p.awake and p.ready and not self.target(p) and p.pos[1] < -3:
                used = {c for t in self.present() for c in t.tiles}
                for spot in ((0, -2), (-1, -2), (0, -3)):
                    if not used.intersection(cells(spot, 2)) and self.sight_at(p.pos, 2, spot, 2, 120):
                        p.pos = spot
                        self.free(p)
                        p.ready = p.bonus = False
                        self.entry_effects(p, 0)
                        self.record["gateStep"] += 1
                        break
        if p.awake:
            return super().approach(p, seek)
        return None


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:], Pursuit)
    else:
        dispatch("watch_pursuit", sys.argv[1:-1], int(sys.argv[-1]))
