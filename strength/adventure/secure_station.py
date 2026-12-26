"""AUD: ending the alliance attempt does not stop a fight still in progress."""

from collections import Counter

from . import secure_day as day
from .chain_catalog import require
from .fort_units import G, R
from .roles_day import mask


def continue_from_loss(f):
    # The legacy stop is after a complete round: no initiative, AI or
    # ongoing-effect state is reset. Nor's death is never a tactical cue.
    require(
        f.finished == "lost-commander" and f.soldiers[0].dead and f.station.active,
        "not the end-of-round checkpoint",
    )
    start = f.tick
    old_actions = len(f.clock.acted)
    f.finished = None
    while f.tick - f.start < f.rule.max_rounds and not f.finished:
        f.tick += 1
        f.owner = "round"
        f.unplayed = set(range(len(f.party)))
        f.assigned.clear()
        if f.roofAt and f.tick > f.roofAt:
            f.enter()
        for _, _, who in f.order:
            for i in G if who == "pair" else (who,):
                f.round_turn(i)
                f.check_progress()
        if not f.onlookers and any(h.awake and f.sight(h, f.enemy[R], 120) for h in f.party):
            f.onlookers = True
        f.station.advance(1)
        f.audit()
        if not f.finished:
            if all(t.life.dead for t in f.party):
                f.finished = "dead"
            elif not any(t.hp or t.life.dying for t in f.party):
                f.finished = "incapacitated"
    if not f.finished:
        f.finished = "window"
    require(f.soldiers[0].dead and (f.tick == start or len(f.clock.acted) > old_actions), "changed encounter")
    f.record["continuation"] = f.tick - start
    f.record["combatRounds"] = f.tick - f.start


class Finish:
    def settle(self):
        if self.finished == "lost-commander":
            self.cut = (self.tick, self.record["combatRounds"], len(self.clock.acted))
            continue_from_loss(self)
        return super().settle()


def actors(policy=day.NORMAL):
    a, b = day.CONTROLLERS[policy]
    return a, type("DefenceUntilSafe", (Finish, b), {})


def from_checkpoint(result, hero):
    """Resume a single unmodified trial. Compare to a clean replay through actors()."""
    _, r, actions, s, f = result
    require(f and f.finished == "lost-commander", "not resumable")
    before = Counter(f.record)
    continue_from_loss(f)
    f.settle()
    f.account()
    require(not f.record["allied"] and not f.record["stone"], "unpaid alliance")
    team = f.party[:4]
    new = dict(r)
    new.update(
        dead=day.positions(team, lambda p: p.life.dead),
        dying=day.positions(team, lambda p: p.life.dying),
        up=day.positions(team, lambda p: p.awake),
        lost=day.patrol(s, f, day.observe(s.men, 7)).dead & ~r["originalDead"],
        returned=mask({f.patrol[p.i] for p in f.escorts if not p.active}, day.TRAIL),
        slots=sum(len(t.used) for t in team),
        ownSlots=len(team[hero].used),
        court=int(f.firstClear is not None),
        roof=int(f.roofAt is not None),
        window=int(f.finished == "window"),
    )
    extra = f.record["power", hero, "flurryAid"] - before["power", hero, "flurryAid"]
    actions["fort/flurryAid"] += extra
    for p in team:
        p.check()
    return day.snapshot(new, s, f, hero, actions), f.record["continuation"]
