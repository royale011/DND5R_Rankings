"""Bounded estimates for a repeated order. Inputs exclude hidden turns and future outcomes."""

from dataclasses import dataclass

from .chain_catalog import require

STYLES = ("measured", "early", "late", "public", "noOrder", "impact", "noBackup", "noAid", "fixed")
READY = ("clear", "before")


@dataclass(frozen=True)
class Exposure:
    foe: str
    # True when the operator acts before this danger. None is unobserved.
    before: bool | None
    loss: int
    control: bool
    contact: bool


@dataclass(frozen=True)
class Exit:
    actor: int
    payment: str
    hp: int
    protection: int
    threats: tuple[Exposure, ...]
    crossing: bool = False


def endangered(exit, style):
    """One exposed spell reader cannot veto an independent, viable exit."""
    require(
        style in STYLES and exit.hp > 0 and exit.protection >= 0 and exit.payment in ("spell", "scroll"),
        "unavailable evacuation",
    )
    # An unobserved order isn't proof of a safe backup. Compare a party
    # willing to risk the unknown position in the order separately.
    exposed = [e for e in exit.threats if e.before is False or e.before is None and style != "late"]
    pressure = sum(e.loss for e in exposed)
    if pressure >= exit.hp + exit.protection:
        return "damage"
    if style != "impact" and any(e.control for e in exposed):
        return "control"
    if style == "early" and (pressure * 2 >= exit.hp + exit.protection or exit.crossing):
        return "narrow"
    if exit.crossing and exposed and style != "late":
        return "crossing"
    return "open"


@dataclass(frozen=True)
class Facts:
    visible: int
    active: int
    down: int
    hurt: int
    # Only presently visible signs. No true HP, readiness or reactive
    # resources of hostile creatures.
    contact: bool
    aid: bool
    immediate: bool
    group_now: bool
    group_soon: bool
    exits: tuple[Exit, ...]


def decide(view, style):
    require(
        style in STYLES
        and 0 < view.active <= view.visible
        and 0 <= view.down <= view.visible - view.active
        and view.hurt <= view.visible - view.down
        and len({h.actor for h in view.exits}) == len(view.exits),
        "invalid snapshot",
    )
    if not view.immediate:
        return "no-route"
    require(bool(view.exits), "operator not found")
    if view.group_now:
        return "together"
    if style == "fixed":
        return "last" if view.down == view.visible - 1 else "wait"
    current, *others = view.exits
    risk = endangered(current, style)
    # A demonstrated imminent attack on the only active character is
    # relevant even if their assailant has not yet inflicted damage.
    if view.active == 1 and view.contact:
        # The forecast of timely assembly only holds if the operator
        # actually spends the action, concentration and spell now.
        return "assemble" if view.group_soon else "last"
    if risk == "open":
        return "wait"
    if style != "noBackup" and any(endangered(h, style) == "open" for h in others):
        return "handoff"
    # A healer has to enable another actual return before the danger.
    if style != "noAid" and view.aid:
        return "care"
    if view.group_soon:
        return "assemble"
    return risk


LEAVE = ("damage", "control", "crossing", "last", "narrow", "together")
