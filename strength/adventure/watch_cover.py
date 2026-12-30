"""A separate order for the patrol: cover S1's retreat and leave the fight with them."""

import sys

from .fort_map import between, shortest
from .fort_units import G, M
from .station_trials import dispatch
from .watch_pursuit import Pursuit
from .watch_support import work
from .watch_trail import Ambush


class Cover(Pursuit):
    def readout(self, stats):
        return [*stats, self.record["departed"]]

    def escort(self, game):
        super().escort(game)
        self.lines = {p.i: p.pos[1] - 6 for p in self.escorts}
        self.leaving = set()

    def check_progress(self):
        super().check_progress()
        if (
            self.escorts
            and not self.finished
            and not any(p.active and (p.hp or p.life.dying) for p in self.party)
        ):
            self.finished = "offsite"

    def player_turn(self, p):
        if p.i < 4:
            return super().player_turn(p)
        if p.life.dying:
            p.life.death_save(self.roll("death"), self.aura(p))
        if not p.awake or Ambush.help_fallen(self, p):
            return
        if self.withdrawals == 3 or self.firstClear or p.hp * 2 <= p.life.maximum or not p.stock["ammo"]:
            self.leaving.add(p.i)
        if p.i not in self.leaving:
            for j in range(2):
                visible = [q for q in self.order_targets(p) if q.i in (M, *G)]
                if not visible:
                    return
                self.record["shot"] += 1
                Ambush.martial(self, p, visible[0], f"rear/{j}")
            return
        if p.busy:
            return
        # Pay Disengage and move south on each turn. At the rally line,
        # use the same out-of-melee test as the other withdrawing guards.
        bound = self.lines[p.i]
        if p.pos[1] > bound:
            occupied = tuple(sorted(t for q in self.present() if q != p for t in q.tiles))
            blocked = tuple(sorted(t for q in self.live() if q.awake for t in q.tiles))
            trip = shortest(
                self.mode,
                p.pos,
                p.size,
                (p.pos[0], bound - 1),
                1,
                5,
                blocked,
                occupied,
                p.parity,
                self.path_limit,
                floor=self.floor,
            )
            self.walk(p, trip, safe=True)
        if (
            p.hp
            and p.pos[1] <= bound
            and all(
                between(self.mode, p.pos, p.size, q.pos, q.size) > q.reach for q in self.live() if q.awake
            )
        ):
            p.active = False
            self.note("covered", p.i, p.pos)
            self.record["departed"] += 1


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:], Cover)
    else:
        dispatch("watch_cover", sys.argv[1:-1], int(sys.argv[-1]))
