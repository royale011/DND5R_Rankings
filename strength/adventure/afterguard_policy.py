"""Evidence for waiting and completing an objective are separate from an award of rest benefits."""

from dataclasses import dataclass

from .chain_catalog import require
from .station_events import ENEMIES

HOUR = 600


@dataclass(frozen=True)
class Watch:
    clear: bool
    intervened: bool
    threats: int
    pending: int
    dying: int
    ongoing: int
    refuge: bool
    observers: int
    # Absolute event ticks. A deadline belongs to the objective, not to recovery.
    interruption: int | None = None
    deadline: int | None = None
    inclusive: bool = True

    def safe(self, through, *, need_observer=False):
        return (
            self.clear
            and self.intervened
            and not self.threats
            and not self.pending
            and not self.dying
            and not self.ongoing
            and self.refuge
            and (not need_observer or self.observers > 0)
            and (self.interruption is None or through < self.interruption)
        )

    def accepts(
        self,
        finish,
        *,
        entered=True,
        delivered=True,
        refreshed=False,
        chapter_allows=False,
        rest_proved=False,
    ):
        if (
            not entered
            or not delivered
            or (refreshed and not (chapter_allows and rest_proved))
            or not self.safe(finish)
        ):
            return False
        if self.deadline is None:
            return True
        return finish <= self.deadline if self.inclusive else finish < self.deadline


def inspect(g):
    here = [p for p in g.party if p.active and not p.life.dead]
    # No credit for anyone left on the trail or already back at home.
    unaccounted = ENEMIES - g.station.defeated
    return Watch(
        g.finished == "cleared",
        g.station.aid_at is not None and not g.station.failed,
        len(unaccounted | set(g.station.active) | {x.i for x in g.live()}),
        len(g.pending) + len(g.incoming),
        sum(p.life.dying for p in here),
        sum(bool(p.burn or p.vanish is not None or p.pinned or p.held) for p in here),
        bool(g.station.gate_held),
        sum(p.awake for p in here),
    )


def due(stabilized, die):
    require(
        type(die) is int and 1 <= die <= 4 and type(stabilized) is int and stabilized >= 0, "unproved onset"
    )
    return stabilized + die * HOUR


def window(start, events, cutoff=None):
    """Only inspect the current instant or the next *realized* event, never sort tasks by future rolls."""
    events = tuple(events)
    require(
        type(start) is int and start >= 0 and all(type(t) is int and t >= start for t in events), "past wake"
    )
    return [t for t in sorted({start, *events}) if cutoff is None or t < cutoff]
