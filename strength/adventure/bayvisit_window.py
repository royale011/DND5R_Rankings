"""A fixed clock and a limited observer for the V13 cleaning passage."""

from dataclasses import dataclass

from .chain_catalog import require

CLOSE = 7200
START = CLOSE - 180
LAUNCH = 7506


@dataclass(frozen=True)
class Visit:
    arrival: int
    stay: int = 24
    notices: str = "people"
    approach: str = "ore"
    told: bool = False
    announced: int | None = None

    def __post_init__(self):
        require(
            self.approach in ("ore", "gallery")
            and self.notices in ("loose", "people", "supplies")
            and self.stay >= 12
            and 600 <= self.arrival
            and self.end < LAUNCH,
            "unknown visit",
        )

    @property
    def end(self):
        return self.arrival + self.stay

    def report(self):
        return {"until": self.announced or self.end} if self.told else None

    def packet(self):
        return {
            "arrival": self.arrival,
            "stay": self.stay,
            "notices": self.notices,
            "from": self.approach,
        }


CASES = {
    "quiet": None,
    "supplies": Visit(3600, notices="supplies"),
    "unclaimed": Visit(3600, notices="loose"),
    "busy": Visit(7008, 30),
    "busy-long": Visit(7008, 150),
    "just-free": Visit(7008, 96),
    "one-late": Visit(7008, 102),
    "inside": Visit(7044),
    "forewarned": Visit(7044, told=True),
    "no-notice": Visit(7044, notices="supplies"),
    "interrupt": Visit(7030),
    "north": Visit(7052, approach="gallery"),
    "later": Visit(7134, 18, told=True),
    "overrun": Visit(7044, 90, told=True, announced=7068),
    "bad-tip": Visit(7140, 36, told=True, announced=7020),
    "blocked": Visit(7014, 192),
    "before-close": Visit(7194),
    "closing": Visit(7200),
    "donning": Visit(7230),
    "don-tie": Visit(7260),
    "geared": Visit(7400),
}


@dataclass(frozen=True)
class Decision:
    looks: tuple
    entered: int | None
    posted: int
    handed: int | None
    guide_exit: int | None


def plan(method, known_until, observe):
    """Only public clock, the agreed method, actual answers and individual observations."""
    require(method in ("exchange", "dress", "spell", "cache"), "unknown method")
    at = max(START, min(CLOSE - 90, known_until or 0))
    sent = None
    checks = []
    while at + 12 < CLOSE:
        at += 6
        busy = observe(at)
        checks.append((at, busy))
        if sent is None and (method != "exchange" or at + 90 >= CLOSE):
            sent = at + 60
        if known_until and at < known_until:
            at = min(known_until, CLOSE - 12)
            continue
        if busy:
            continue
        if sent is None:
            return Decision(tuple(checks), at + 6, at + 90, at + 24, at + 30)
        return Decision(tuple(checks), at + 6, sent, None, None)
    require(sent is not None and sent < CLOSE, "no time to leave")
    return Decision(tuple(checks), None, sent, None, None)


def schedule(method, visit):
    until = visit.report()["until"] if visit and visit.told else None
    return plan(method, until, lambda t: bool(visit and visit.arrival <= t < visit.end))


def predict(method, visit):
    """Independent timing check for the fixed pressure cases. Not passed to the controller."""
    p = schedule(method, visit)
    if p.entered is None:
        return "blocked", 13 if method != "spell" else 16, None
    if visit and visit.notices == "people" and p.entered < visit.end:
        return "contact", 16 if method == "spell" else 13, max(visit.arrival, p.entered)
    if method == "cache":
        taken = bool(
            visit and visit.notices != "supplies" and visit.arrival + 6 <= p.entered
        )
        return "dress" if taken else "kit", 13 if taken else 15, None
    if method == "spell":
        return "ward", 16, None
    return ("kit", 15, None) if p.handed else ("dress", 13, None)
