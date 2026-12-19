"""Portal access in Buried Dynasty. No universal scroll reading or automatic transit."""

import sqlite3
from dataclasses import dataclass
from fractions import Fraction as F

from strength.build_scope import admitted

from .chain_catalog import require
from .field_challenges import Check, probability
from .social_actions import flags


@dataclass(frozen=True)
class Reader:
    basis: str
    cast: F | None

    def __post_init__(self):
        require(self.cast is None or type(self.cast) is F and 0 <= self.cast <= 1, "unverified spell check")


def registers(folder):
    """Only reviewed careers in the original book scope, with the appropriate printing."""
    path = (folder / "rules" / "resource-index.sqlite3").resolve().as_uri()
    db = sqlite3.connect(path + "?mode=ro&immutable=1", uri=True)
    try:
        return list(
            db.execute("""
            SELECT identity,id,permission,unlock_level,condition
            FROM career_spell
            WHERE variant='same' AND id IN ('r1/spell/XPHB/Sending','r1/spell/PHB/Sending')
            AND unlock_level BETWEEN 1 AND 13 ORDER BY 1,2,3,4,5
        """)
        )
    finally:
        db.close()


def permits(records):
    grouped = {}
    for key, spell, source, level, clause in records:
        require(source in ("class_list", "always", "list") and 1 <= level <= 13, "check new Sending route")
        if clause:
            if key == "base:Spellcaster Sidekick/TCE":
                require(clause.split(": ")[-1] in ("mage", "prodigy", "healer"), "sidekick list")
            elif key == "Wizard/Theurgy/Peace Domain/TCE" and source == "always":
                continue
            else:
                raise ValueError("unsupported list access: " + key)
        routes = grouped.setdefault(key, set())
        routes.add(source)
    return {
        key: "listed" if "class_list" in ways else "expanded" if "list" in ways else "always-prepared"
        for key, ways in grouped.items()
    }


def reader(identity, entity, variant, level, seat, lists, *, strict_multiclass=False):
    """Positive identification only. A blank is not a zero for the class or team."""
    require(level == 13, "the test is for 13th level")
    if entity == "build":
        career = admitted()[identity, variant].classes[:level]
        if any(career.count(name) >= 5 for name in ("Wizard", "Bard", "Cleric")):
            return Reader("listed", F(1))
        if career.count("Rogue") == 9 and career.count("Wizard") == 4:
            # The admitted hybrid has INT 20 and a 4th-level slot, but neither
            # class prepares spells of 3rd level. Keep the two readings distinct.
            if strict_multiclass:
                return Reader("hybrid-check", probability(Check(5), 13))
            return Reader("hybrid-slot", F(1))
        return Reader("unresolved", None)
    if identity in lists:
        return Reader(lists[identity], F(1))
    if identity == "Rogue/Thief/XPHB":
        return Reader("use-magic-device", probability(seat.actor["Arcana"], 13))
    # Do not grant every cleric spell to a Divine Soul, every wizard spell to
    # an ally or a specific spell via a feat that wasn't actually selected.
    return Reader("unresolved", None)


@dataclass(frozen=True)
class Relay:
    # What Wei can still do *when* the party discusses an exit.
    live: bool = False
    within_30: bool = False
    visible: bool = False
    arranged: bool = False
    monitors: bool = False

    def __post_init__(self):
        flags(self.live, self.within_30, self.visible, self.arranged, self.monitors)

    def connected(self):
        return self.live and self.within_30 and self.visible


@dataclass(frozen=True)
class Response:
    method: str
    contacted: bool
    scroll: str
    source: str

    def __post_init__(self):
        require(self.scroll in ("intact", "spent", "destroyed", "lost"), "unknown item disposition")


def request(*, scroll, readable, cast, spy, asked, relay, interrupted=False, block=False):
    """A suggestion is not a casting. Resolve the offer separately from using the gate."""
    flags(readable, spy, asked, interrupted, block)
    require(scroll in ("intact", "spent", "lost", "destroyed"), "scroll state")
    require(cast is None or type(cast) is bool, "cast outcome")
    use = scroll == "intact" and readable and (asked or spy)
    require(use or (cast is None and not interrupted), "no eligible attempt")
    if use:
        if interrupted:
            require(cast is None, "interruption precedes completion")
            return Response("interrupted", False, "intact", "open")
        require(cast is not None, "missing check result")
        if cast:
            return Response("blocked" if block else "scroll", not block, "spent", "rules")
        scroll = "destroyed"
    if scroll == "spent":
        # Explicit author event for a previously used scroll. This is not an
        # inference from a lingering sensor or an extra party spell slot.
        return Response("Wei", True, scroll, "printed")
    if relay.connected() and (relay.arranged or relay.monitors):
        return Response("agreed" if relay.arranged else "observed", True, scroll, "control")
    return Response("pending", False, scroll, "open")


def transit(response, *, portal_formed, entered, same_city):
    flags(portal_formed, entered, same_city)
    require(not entered or portal_formed, "no portal")
    return response.contacted and portal_formed and entered and same_city


def connection(reader, relay, *, spy=True, asked=True):
    """One handover. No second roll on a disintegrated scroll, even by a better reader."""
    succeeds = reader.cast if reader.cast is not None and (asked or spy) else F()
    readable = reader.cast is not None and (asked or spy)
    other = request(
        scroll="intact",
        readable=readable,
        cast=False if readable else None,
        spy=spy,
        asked=asked,
        relay=relay,
    )
    if readable:
        direct = request(scroll="intact", readable=True, cast=True, spy=spy, asked=asked, relay=relay)
        require(direct.contacted and direct.scroll == "spent", "scroll not consumed")
    return {
        "direct": succeeds,
        "intact": (1 - succeeds) * (other.scroll == "intact"),
        "destroyed": (1 - succeeds) * (other.scroll == "destroyed"),
        "relay": (1 - succeeds) * other.contacted,
        "unresolved": (1 - succeeds) * (not other.contacted),
    }


@dataclass(frozen=True)
class Sensor:
    """Clock in minutes. An existing sensor is different from an offer to cast again."""

    completed: int
    dispelled: int | None = None
    lost_concentration: int | None = None

    def __post_init__(self):
        require(
            type(self.completed) is int
            and self.completed >= 0
            and all(
                t is None or type(t) is int and t >= self.completed
                for t in (self.dispelled, self.lost_concentration)
            ),
            "sensor chronology",
        )

    def present(self, now):
        require(type(now) is int and now >= 0, "wrong clock")
        return self.completed <= now < self.completed + 10 and all(
            t is None or now < t for t in (self.dispelled, self.lost_concentration)
        )

    def line(self, now, *, close, visible, arranged=False, monitors=False):
        return Relay(self.present(now), close, visible, arranged, monitors)


def recast(
    *,
    start,
    at,
    save,
    knowledge,
    blocked_until=None,
    agreed_failure=False,
    target_expects=False,
    uninterrupted=True,
):
    """One new casting against a creature. No second attempt on a protected target."""
    require(
        type(start) is int
        and type(at) is int
        and at >= start >= 0
        and type(save) is int
        and knowledge in ("firsthand", "extensive")
        and (blocked_until is None or type(blocked_until) is int and blocked_until >= 0),
        "recast conditions",
    )
    flags(agreed_failure, target_expects, uninterrupted)
    require(not agreed_failure or target_expects, "no automatic surrender of the save")
    if not uninterrupted or (blocked_until is not None and start < blocked_until):
        return F(0)
    if not Sensor(start + 10).present(at):
        return F(0)
    if agreed_failure:
        return F(1)
    return 1 - probability(Check(save - (5 if knowledge == "extensive" else 0)), 17)


def contacts(person, anchor):
    """Direct scroll coverage and separate communication opportunities. No outcome imputation."""
    require(anchor in ("Ref", "Bard"), "unknown fourth seat")
    best = Reader("party-bard", F(1)) if anchor == "Bard" else person
    inactive = Sensor(0).line(10, close=True, visible=True, monitors=True)
    alive = Sensor(0).line(9, close=True, visible=True, monitors=True)
    early = connection(best, alive)
    late = connection(best, inactive)
    # This counterfactual is conditional on Wei deciding to reach Zhong Yin
    # again, with no save protection or disruption and visible recipients.
    attempted = late["unresolved"]
    f = recast(start=10, at=20, save=2, knowledge="firsthand")
    e = recast(start=10, at=20, save=2, knowledge="extensive")
    return {
        "viaScroll": late["direct"],
        "unmapped": F(best.cast is None),
        "spentNoMessage": late["destroyed"],
        "openWithoutRelay": attempted,
        "liveRelay": early["direct"] + early["relay"],
        "newCast": late["direct"] + attempted * f,
        "familiar": late["direct"] + attempted * e,
    }
