"""Blind assignment at the fork. Only the facts already shared by the four PCs."""

from dataclasses import dataclass
from fractions import Fraction as F

from .chain_catalog import require

MODES = (
    "regular",
    "cautious",
    "bold",
    "noSplit",
    "noReport",
    "sameDriver",
    "avoidKnown",
    "window",
    "injury",
    "capacity",
)
HOUR = 3600


@dataclass(frozen=True)
class Member:
    name: str
    hp: int
    maximum: int
    die: int
    heal: bool
    kit: int
    slots: int
    armor: int
    persuasion: int
    stealth: int
    perception: int
    missile: bool

    @property
    def fraction(self):
        return F(self.hp, self.maximum)


@dataclass(frozen=True)
class Fork:
    at: int
    location: bool
    trail: bool
    guide: bool
    people: tuple[Member, ...]


def brief(observation, sheets):
    require(
        observation["phase"] == "rested"
        and set(sheets) == {p["id"] for p in observation["members"]}
        and len(sheets) == 4,
        "incomplete observation",
    )
    crew = []
    for p in observation["members"]:
        person = p["id"]
        rules = sheets[person]
        slots = sum(p["slots"])
        require(
            p["able"] and 0 < p["hp"] <= p["max"] == rules["hp"] and (p["word"] is None or slots > 0),
            "invalid person",
        )
        crew.append(
            Member(
                person,
                p["hp"],
                p["max"],
                p["hd"],
                bool(p["word"]),
                p["kit"],
                slots,
                rules["armor"],
                rules["persuasion"],
                rules["stealth"],
                rules["perception"],
                slots > 0 and rules["missile"],
            )
        )
    return Fork(
        observation["at"],
        bool(observation["location"]),
        observation["dragged"],
        observation["volunteer"],
        tuple(crew),
    )


def order(priority, team, guide, driver):
    # No hidden enemy state, grades, seeds, simulated results or item locations.
    # A specialist in speaking is more useful after a detention is confirmed.
    speaker = max(x.persuasion for x in team)
    scout = max(x.stealth for x in team)
    spot = max(x.perception for x in team)
    preparation = (speaker if priority else 0, spot if not guide else 0, scout if not guide else 0)
    return (
        *preparation,
        min(x.fraction for x in team),
        sum(x.heal for x in team),
        sum(x.missile for x in team),
        sum(x.armor for x in team),
        sum(x.slots for x in team),
        sum(x.kit > 0 for x in team),
        sum(x.die for x in team),
        sum(x.hp for x in team),
        driver.hp,
    )


def candidates(state, kind):
    require(kind in MODES, "unknown attitude")
    out = {}
    for d in state.people:
        team = tuple(x for x in state.people if x.name != d.name)
        require(len(team) == 3, "missing actor")
        if kind == "sameDriver" and d.name != "warlock":
            continue
        if d.hp <= 1 or d.fraction < (F(1, 2) if kind == "cautious" else F(1, 3)):
            continue
        if not any(x.heal for x in team):
            continue
        if kind == "cautious":
            if min(x.fraction for x in team) < F(3, 4) or not any(x.kit for x in team):
                continue
        elif kind == "bold":
            if min(x.hp for x in team) <= 1 or sum(x.fraction <= F(1, 2) for x in team) > 1:
                continue
        elif min(x.fraction for x in team) <= F(1, 2):
            continue
        out[d.name] = order(state.location and kind != "noReport", team, state.guide, d)
    return out


def decide(state, baseline, kind="regular"):
    require(kind in MODES and baseline in ("pursue", "regroup"), "wrong decision phase")
    if kind == "noSplit":
        return baseline, "together"
    # The driver has to retrieve the oxen and stand, drive and actually sign
    # before closing. Do not count on unverified protection overnight.
    if state.at + 120 + 3 + 4 * HOUR + 600 > 6 * HOUR:
        return baseline, "late"
    known = state.location and kind != "noReport"
    if not (known or state.trail or state.guide):
        return baseline, "noLead"
    # Contrast two reasons to pay for leaving someone behind. A guide
    # volunteered for the immediate trip only in this project condition.
    # The order itself puts no deadline on freeing the captive.
    if kind in ("window", "injury") and baseline != "regroup":
        return baseline, "readyTogether"
    if kind == "window" and not state.guide:
        return baseline, "noWindow"
    if kind == "capacity" and (not state.guide or not any(m.heal and m.slots >= 2 for m in state.people)):
        return baseline, "preserveRescue"
    if (kind == "avoidKnown" and known) or (kind == "cautious" and not state.guide):
        return baseline, "keepStrength"
    pool = candidates(state, kind)
    if not pool:
        return baseline, "unready"
    result = [i for i, k in pool.items() if k == max(pool.values())]
    # Avoid a seat-order tiebreak. An exact tie defers to keeping all four.
    if len(result) != 1:
        return baseline, "tie"
    return result[0], "split"
