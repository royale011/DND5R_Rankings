"""A clock belongs to a location, not to the observer who first notices it."""

from dataclasses import dataclass, field

from .chain_catalog import require
from .pyarados import THREAT


@dataclass
class Clock:
    arrived: int = 0
    warned: int | None = None
    alarm: int | None = None
    intervention: int | None = None
    hall: int | None = None
    now: int = 0
    acted: set = field(default_factory=set)

    @property
    def start(self):
        return min((v for v in (self.intervention, self.hall) if v is not None), default=None)

    @property
    def failed(self):
        limit = self.arrived + THREAT
        return (self.intervention is None or self.intervention >= limit) and self.now >= limit

    def event(self, name, tick):
        require(
            name in ("warned", "alarm", "intervention", "hall") and type(tick) is int and tick >= self.now,
            "invalid event or backwards time",
        )
        self.now = tick
        if getattr(self, name) is None:
            setattr(self, name, tick)

    def claim(self, actor, tick):
        require(
            self.start is not None
            and tick >= self.start
            and tick >= self.now
            and (actor, tick) not in self.acted,
            "duplicate, early or backwards turn",
        )
        self.now = tick
        require(not self.failed, "unopposed deadline")
        self.acted.add((actor, tick))


@dataclass
class Evidence:
    """Only witnessed acts. A result has to be attributed before an observer may use it."""

    cast: dict = field(default_factory=dict)
    impact: dict = field(default_factory=dict)

    def notice(self, who, tick, kind, *, seen=True, attributed=True):
        require(kind in ("cast", "hurt", "blocked", "freed", "revived", "stopped"), "unpriced signal")
        if not seen or not attributed:
            return
        if kind == "cast":
            self.cast[who] = tick
        else:
            self.impact[who] = (tick, kind)

    def rank(
        self,
        who,
        tick,
        *,
        focus=False,
        gripped=False,
        near=False,
        clear=True,
        immediate=False,
        distance=0,
        position=(0, 0),
        policy="consequence",
    ):
        require(policy in ("consequence", "cast", "formation", "effect"), "invalid threat policy")
        seen = self.cast.get(who, -10) >= tick - 1
        effect = self.impact.get(who, (-10, ""))[0] >= tick - 1
        urgent = seen if policy == "cast" else effect if policy != "formation" else False
        # An already restrained target at arm's reach, current focus, ability to
        # interfere and actual approach all precede a bare casting cue.
        return (
            urgent,
            gripped,
            focus,
            immediate,
            near,
            clear,
            -distance,
            seen and policy == "consequence",
            position,
        )
