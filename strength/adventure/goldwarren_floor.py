"""Visible contact windows in G1, not a frequency model of GM interventions."""

from dataclasses import dataclass
from fractions import Fraction as F

from .chain_catalog import require
from .field_challenges import Check, probability
from .social_actions import assign, flags


@dataclass(frozen=True)
class Floor:
    trigger: str = "none"
    on_table: bool = True
    operator: bool = False
    before: bool = True
    free_hand: bool = True
    interaction: bool = True
    spare_action: bool = False
    bonus_free: bool = True
    restrained: bool = False
    light: str = "bright"
    obstruction: bool = False
    observer_on_table: bool = False
    saw_recovery: bool = False
    steal_later: bool = False
    still_holds: bool = True

    def __post_init__(self):
        require(
            self.trigger in ("none", "grapple", "panel", "prone", "unconscious", "opportunity"),
            "unknown trigger",
        )
        require(self.light in ("bright", "dim", "dark"), "unknown visibility")
        flags(
            self.on_table,
            self.operator,
            self.before,
            self.free_hand,
            self.interaction,
            self.spare_action,
            self.bonus_free,
            self.restrained,
            self.obstruction,
            self.observer_on_table,
            self.saw_recovery,
            self.steal_later,
            self.still_holds,
        )
        require(not self.operator or self.trigger == "panel" and self.on_table, "invalid operator")
        require(not self.observer_on_table or self.trigger == "panel", "no shaking floor")
        require(not self.saw_recovery or self.trigger not in ("none", "grapple"), "unavailable recovery")


def shake(dex_save, *, operator=False, on_table=True, legs=2):
    require(type(dex_save) is int and type(legs) is int and legs >= 0, "invalid turntable actor")
    flags(operator, on_table)
    return F(0) if operator or not on_table else 1 - probability(Check(dex_save, advantage=legs > 2), 16)


def dropped(scene):
    if scene.trigger == "panel":
        return shake(1, operator=scene.operator, on_table=scene.on_table)
    return F(int(scene.trigger in ("prone", "unconscious", "opportunity")))


def move(scene, feet, speed, *, down=False, swift=False):
    """A single timely turn. Either use the spare action to Dash or to interact again."""
    require(type(feet) is int and feet >= 0 and type(speed) is int and speed >= 0, "invalid route")
    flags(down, swift)
    if not scene.before or not scene.free_hand or scene.obstruction:
        return "miss"
    if not (scene.interaction or scene.spare_action):
        return "miss"
    if feet == 0:
        return "take" if scene.interaction else "utilize"
    if scene.restrained or speed == 0:
        return "miss"
    # No free standing. Crawling an undamaged lane is also legal but is
    # never faster than standing for a route over half one's speed.
    cost = feet + (speed // 2 if down else 0)
    if cost <= speed:
        return "take" if scene.interaction else "utilize"
    bonus = scene.bonus_free and swift
    if cost <= 2 * speed and bonus:
        return "bonus" if scene.interaction else "bonus-utilize"
    if scene.spare_action and scene.interaction and cost <= (2 + int(bonus)) * speed:
        return "dash" if cost <= 2 * speed else "double"
    return "miss"


def acquisition(seats, scene, feet):
    """One designated lookout, no pre-knowledge of a particular paper or prince's roll."""
    actors = tuple(s.actor for s in seats)
    i, _ = assign(actors, ("Perception",))
    observer = seats[i]
    check = observer.actor["Perception"]
    sight = (
        F()
        if scene.light == "dark" or scene.obstruction
        else probability(check, 12)
        if scene.light == "bright"
        else probability(check._replace(advantage=False), 12) ** (1 if check.advantage else 2)
    )
    floor = shake(observer.dex_save) if scene.observer_on_table else F()
    fall = dropped(scene)
    immediate = dash = use = bonus = F()
    for down, w in ((True, floor), (False, 1 - floor)):
        if not w:
            continue
        action = move(scene, feet, observer.speed, down=down, swift=observer.swift)
        if action != "miss":
            immediate += fall * sight * w
            dash += fall * sight * w * (action in ("dash", "double"))
            use += fall * sight * w * (action in ("utilize", "bonus-utilize"))
            bonus += fall * sight * w * (action in ("bonus", "bonus-utilize", "double"))
    # The later witness must independently have seen the recovery, and get access.
    late = F()
    if scene.steal_later and scene.saw_recovery:
        thief, _ = assign(actors, ("Sleight",))
        late = (fall - immediate) * probability(actors[thief]["Sleight"], 14)
    require(0 <= immediate + late <= fall <= 1, "bad custody")
    return {
        "drop": fall,
        "noticed": fall * sight,
        "immediate": immediate,
        "dash": dash,
        "use": use,
        "bonus": bonus,
        "late": late,
        "kept": (immediate + late) * scene.still_holds,
    }
