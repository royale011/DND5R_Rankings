"""AUD pp. 68–70. Aiding the garrison, resolving threats and concluding the mission are separate."""

from dataclasses import dataclass, field

from .chain_catalog import require
from .pyarados import COURT, DANGERS, INSIDE, NOR, THREAT, TRAIL, Aftermath
from .rescue_targets import Casualty, Ruling

REFUGE = tuple(f"S6-{i}" for i in range(1, 7))
DEFENDERS = COURT + INSIDE + (NOR,)
HOSTILES = {area: tuple(entries) for area, entries in DANGERS.items()}
ENEMIES = frozenset(unit for group in HOSTILES.values() for unit in group)
START_HP = dict(
    zip((*HOSTILES["S1"], *HOSTILES["S2"], *HOSTILES["S5"]), (100, 100, 150, 294, 81, 136, 220), strict=True)
)


@dataclass
class Station:
    ruling: Ruling = Ruling.MISSION
    trail_alive: frozenset = field(default_factory=frozenset)
    trail_dead: frozenset = field(default_factory=frozenset)
    elapsed: int = 0
    aid_at: int | None = field(default=None, init=False)
    failed: bool = field(default=False, init=False)
    active: set = field(default_factory=lambda: set(HOSTILES["S1"] + HOSTILES["S2"]), init=False)
    defeated: set = field(default_factory=set, init=False)
    withdrawn: set = field(default_factory=set, init=False)
    roster: dict = field(init=False)
    gate_held: bool = field(default=False, init=False)
    roof_reason: str | None = field(default=None, init=False)

    def __post_init__(self):
        require(
            self.trail_alive | self.trail_dead <= frozenset(TRAIL) and not self.trail_alive & self.trail_dead,
            "unverified road survivors",
        )
        require(type(self.elapsed) is int and self.elapsed >= 0, "invalid station clock")
        self.roster = {key: Casualty(4, 4, True, self.ruling) for key in REFUGE}
        self.roster.update({key: Casualty(65, 65, True, self.ruling) for key in COURT + INSIDE})
        self.roster[NOR] = Casualty(161, 161, True, self.ruling)
        self.advance(0)

    def advance(self, rounds):
        require(type(rounds) is int and rounds >= 0, "cannot undo time")
        self.elapsed += rounds
        if self.aid_at is None and self.elapsed >= THREAT:
            for casualty in self.roster.values():
                casualty.kill("unopposed")
            self.active.clear()
            self.failed = True

    def aid(self):
        require(not self.failed, "deadline passed")
        if self.aid_at is None:
            self.aid_at = self.elapsed

    def intervene(self):
        self.aid()
        if self.gate_held:
            return
        self.gate_held = True
        for name in COURT:
            # The original entry wound is applied only once. This never
            # undoes a prior injury or revives a fallen combatant.
            x = self.roster[name]
            x.hp = min(49, x.hp)

    def retreat(self, name, *, out_of_reach):
        require(
            name in COURT and self.gate_held and self.roster[name].hp and out_of_reach,
            "a retreat order is not an escape",
        )
        self.withdrawn.add(name)

    def roof(self, reason):
        require(not self.failed and reason in ("entered", "cleared", "engaged"), "unknown activation")
        if self.roof_reason is not None:
            return
        if reason == "cleared":
            require(set(HOSTILES["S1"] + HOSTILES["S2"]) <= self.defeated, "live defenders")
        self.roof_reason = reason
        self.active.update(HOSTILES["S5"])

    def defeat(self, foe):
        require(foe in self.active and not self.failed, "duplicate or inactive enemy")
        self.active.remove(foe)
        self.defeated.add(foe)
        if not self.roof_reason and not self.active:
            self.roof("cleared")

    def report(self, *, met=False, stone=False, offered=False, locals_safe=None):
        live = {k for k in DEFENDERS if self.roster[k].hp or self.roster[k].stable}
        dead = {k for k in DEFENDERS if self.roster[k].dead}
        if locals_safe is not None:
            require(
                0 <= locals_safe <= sum(bool(self.roster[k].hp or self.roster[k].stable) for k in REFUGE),
                "unverified evacuees",
            )
        return Aftermath(
            self.trail_alive | live,
            self.trail_dead | dead,
            frozenset() if self.failed else ENEMIES - self.defeated,
            locals_safe,
            bool(met and self.roster[NOR].hp),
            stone,
            offered,
        ).settle()
