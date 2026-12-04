from __future__ import annotations

from dataclasses import replace

"""Auditable 2024 base-class damage calibration routes.

The routines here intentionally model a small set of repeatable class anchors at
levels 4, 5, 11, and 17.  Every limited setup is paid inside the combat window,
and every damage round has a matching action-ledger row.
"""

from .core.model import (
    ActionRound,
    AttackEvent,
    DamageDice,
    DamageRoutine,
    DprCategory,
    ExecutionLedger,
    FirstHitAdvantageSequenceEvent,
    FirstHitRiderEvent,
    MissAdvantageSequenceEvent,
    ResourceUse,
    SaveEvent,
    VexAttackProfile,
    VexFirstHitRider,
    VexSequenceEvent,
    VexSequenceRound,
)
from .core.reference import reference_for


CALIBRATION_LEVELS = (4, 5, 11, 17)


def _dice(count: int, sides: int, label: str = "") -> DamageDice:
    return DamageDice(count, sides, label=label)


def _gwf(count: int, sides: int, label: str = "") -> DamageDice:
    """Broad 2024 Great Weapon Fighting reading; every affected die has a floor of 3."""

    return DamageDice(count, sides, label=label, minimum_roll=3)


def _pb(level: int) -> int:
    return 2 + (level - 1) // 4


def _ability_mod(level: int) -> int:
    return 4 if level < 8 else 5


def _cantrip_dice(level: int) -> int:
    return 1 + int(level >= 5) + int(level >= 11) + int(level >= 17)


def _ordinal(level: int) -> str:
    if level == 1:
        return "1st"
    if level == 2:
        return "2nd"
    if level == 3:
        return "3rd"
    return f"{level}th"


def _target_ac(level: int, category: DprCategory) -> float:
    return reference_for(level, category)[1].median_ac


def _save_bonus(level: int, category: DprCategory, ability: str) -> float:
    return reference_for(level, category)[1].median_saves[ability]


def _round(
    number: int,
    *,
    actions: tuple[str, ...] = (),
    action_types: tuple[str, ...] = (),
    bonus_actions: tuple[str, ...] = (),
    movement: str = "",
    notes: tuple[str, ...] = (),
    extra_action_sources: tuple[str, ...] = (),
    extra_action_allowed_types: tuple[tuple[str, ...], ...] = (),
) -> ActionRound:
    return ActionRound(
        phase="combat",
        round_number=number,
        actions=actions,
        action_types=action_types,
        bonus_actions=bonus_actions,
        movement=movement,
        notes=notes,
        extra_action_sources=extra_action_sources,
        extra_action_allowed_types=extra_action_allowed_types,
    )


def _resource(
    name: str,
    recovery: str,
    *,
    amount: float = 1,
    available: float | None = 1,
    timing: str = "damage",
    kind: str = "feature",
    phase: str = "combat",
    round_number: int = 1,
    pool: str = "",
) -> ResourceUse:
    return ResourceUse(
        name=name,
        amount=amount,
        available=available,
        recovery=recovery,
        timing=timing,
        kind=kind,
        phase=phase,
        round_number=round_number,
        pool=pool,
    )


def _execution(
    rounds: tuple[ActionRound, ...],
    *,
    damage_rounds: int = 1,
    precombat_setup_rounds: int = 0,
    combat_setup_rounds: int = 0,
    preparation_time: str = "none",
    duration: str = "instantaneous",
    concentration: bool = False,
    resources: tuple[ResourceUse, ...] = (),
    target_access: str,
    failure_points: tuple[str, ...],
) -> ExecutionLedger:
    return ExecutionLedger(
        rounds=rounds,
        precombat_setup_rounds=precombat_setup_rounds,
        combat_setup_rounds=combat_setup_rounds,
        damage_rounds=damage_rounds,
        preparation_time=preparation_time,
        duration=duration,
        concentration=concentration,
        resource_uses=resources,
        target_access=target_access,
        failure_points=failure_points,
    )


def _at_will_attack_cantrip(
    class_name: str,
    spell_name: str,
    level: int,
    die_sides: int,
    range_feet: int,
    *,
    flat_damage: int = 0,
    extra_note: str = "",
) -> DamageRoutine:
    category: DprCategory = "ranged_sustained"
    event_name = f"{spell_name} attack"
    return DamageRoutine(
        name=f"{class_name} {level} {spell_name} Sustained",
        burst_window="sustained",
        recovery="at_will",
        range_band=f"ranged {range_feet} ft",
        setup="none",
        events=(
            AttackEvent(
                name=event_name,
                count=1,
                attack_bonus=_pb(level) + _ability_mod(level),
                damage=(_dice(_cantrip_dice(level), die_sides, spell_name),),
                flat_damage=flat_damage,
                target_ac=_target_ac(level, category),
            ),
        ),
        category=category,
        level=level,
        notes=tuple(
            note
            for note in (
                "At-will cantrip; no prior hit, item, or external condition is assumed.",
                extra_note,
            )
            if note
        ),
        option_name=class_name,
        execution=_execution(
            (_round(1, actions=(f"Cast {spell_name}",), action_types=("magic",)),),
            target_access=f"one visible target within {range_feet} feet and a clear attack line",
            failure_points=("spell attack misses", "cover or range prevents the attack"),
        ),
    )
def _at_will_save_cantrip(
    class_name: str,
    spell_name: str,
    level: int,
    die_sides: int,
    save_ability: str,
    range_feet: int,
    *,
    flat_damage: int = 0,
    extra_note: str = "",
) -> DamageRoutine:
    category: DprCategory = "ranged_sustained"
    return DamageRoutine(
        name=f"{class_name} {level} {spell_name} Sustained",
        burst_window="sustained",
        recovery="at_will",
        range_band=f"ranged {range_feet} ft",
        setup="none",
        save_events=(
            SaveEvent(
                name=spell_name,
                count=1,
                save_dc=8 + _pb(level) + _ability_mod(level),
                save_bonus=_save_bonus(level, category, save_ability),
                save_ability=save_ability,
                damage=(_dice(_cantrip_dice(level), die_sides, spell_name),),
                flat_damage=flat_damage,
                on_success="none",
            ),
        ),
        category=category,
        level=level,
        notes=tuple(
            note
            for note in (
                "At-will cantrip; the target takes no damage on a successful save.",
                extra_note,
            )
            if note
        ),
        option_name=class_name,
        execution=_execution(
            (_round(1, actions=(f"Cast {spell_name}",), action_types=("magic",)),),
            target_access=f"one target within {range_feet} feet",
            failure_points=("target succeeds on its save", "range or line of effect fails"),
        ),
    )


def _artificer_fire_bolt(level: int) -> DamageRoutine:
    return _at_will_attack_cantrip("Artificer", "Fire Bolt", level, 10, 120)


def _bard_true_strike(level: int) -> DamageRoutine:
    category: DprCategory = "ranged_sustained"
    radiant_dice = _cantrip_dice(level) - 1
    damage = [_dice(1, 8, "light crossbow")]
    if radiant_dice:
        damage.append(_dice(radiant_dice, 6, "True Strike"))
    return DamageRoutine(
        name=f"Bard {level} True Strike Light Crossbow Sustained",
        burst_window="sustained",
        recovery="at_will",
        range_band="ranged 80 ft normal range",
        setup="none",
        events=(
            AttackEvent(
                name="True Strike light crossbow attack",
                count=1,
                attack_bonus=_pb(level) + _ability_mod(level),
                damage=tuple(damage),
                flat_damage=_ability_mod(level),
                target_ac=_target_ac(level, category),
            ),
        ),
        category=category,
        level=level,
        resources=("1 crossbow bolt",),
        notes=(
            "True Strike uses Charisma for the attack and damage rolls.",
            "Its extra Radiant damage is 0/1d6/2d6/3d6 at levels 4/5/11/17.",
        ),
        option_name="Bard",
        execution=_execution(
            (_round(1, actions=("Cast True Strike and make its light crossbow attack",), action_types=("magic",)),),
            resources=(
                _resource(
                    "Crossbow bolts",
                    "encounter_low_cost",
                    available=20,
                    kind="other",
                    pool="carried crossbow bolts",
                ),
            ),
            target_access="one target within the light crossbow's 80-foot normal range",
            failure_points=("the spell-granted weapon attack misses", "cover or range prevents the attack", "bolts run out"),
        ),
    )


def _cleric_true_strike_crossbow(level: int) -> DamageRoutine:
    category: DprCategory = "ranged_sustained"
    radiant_dice = _cantrip_dice(level) - 1
    divine_strike_dice = 2 if level >= 14 else 1 if level >= 7 else 0
    damage = [_dice(1, 10, "heavy crossbow")]
    if radiant_dice:
        damage.append(_dice(radiant_dice, 6, "True Strike"))
    if divine_strike_dice:
        damage.append(_dice(divine_strike_dice, 8, "Divine Strike"))
    return DamageRoutine(
        name=f"Cleric {level} Sage Protector True Strike Heavy Crossbow Sustained",
        burst_window="sustained",
        recovery="at_will",
        range_band="ranged 100 ft normal range",
        setup="none after character-build choices and equipment purchase",
        events=(
            AttackEvent(
                name="True Strike heavy crossbow attack",
                count=1,
                attack_bonus=_pb(level) + _ability_mod(level),
                damage=tuple(damage),
                flat_damage=_ability_mod(level),
                target_ac=_target_ac(level, category),
            ),
        ),
        category=category,
        level=level,
        resources=("1 crossbow bolt",),
        notes=(
            "The ordinary Sage background supplies Magic Initiate (Wizard); the feat selects Wisdom and True Strike.",
            "Protector supplies martial-weapon proficiency; the ranged Heavy property still requires Dexterity 13 to avoid Disadvantage.",
            "At level 7 the weapon branch of Blessed Strikes adds Divine Strike, improving from 1d8 to 2d8 at level 14.",
            "True Strike is a Wizard cantrip for this character, so Potent Spellcasting is not combined with this route.",
            "The 110 GP class starting-gold package can buy the 50 GP weapon, bolts, a holy symbol, and basic armor; attacking two-handed means no Shield benefit during the shot.",
        ),
        option_name="Cleric",
        execution=_execution(
            (_round(1, actions=("Cast True Strike and make its heavy crossbow attack",), action_types=("magic",)),),
            preparation_time="Sage background, Wisdom Magic Initiate (Wizard), True Strike, Protector, and Dexterity 13 selected at character creation",
            resources=(
                _resource(
                    "Crossbow bolts",
                    "encounter_low_cost",
                    available=20,
                    kind="other",
                    pool="carried crossbow bolts",
                ),
            ),
            target_access="one target within the heavy crossbow's 100-foot normal range",
            failure_points=(
                "the spell-granted weapon attack misses",
                "cover or range prevents the attack",
                "bolts run out",
                "the build lacks Dexterity 13 and suffers the Heavy weapon Disadvantage",
            ),
        ),
    )


def _druid_starry_wisp(level: int) -> DamageRoutine:
    potent = _ability_mod(level) if level >= 7 else 0
    range_feet = 360 if level >= 15 else 60
    if level >= 15:
        elemental_note = (
            "Elemental Fury: Potent Spellcasting adds Wisdom to Druid cantrip damage, and "
            "Improved Elemental Fury increases Starry Wisp's 60-foot range by 300 feet."
        )
    elif potent:
        elemental_note = "The Elemental Fury: Potent Spellcasting branch adds Wisdom to Druid cantrip damage."
    else:
        elemental_note = ""
    extra_note = "Starry Wisp must be selected as one of the Druid's known cantrips; it is not a Long-Rest preparation."
    if elemental_note:
        extra_note = f"{extra_note} {elemental_note}"
    return _at_will_attack_cantrip(
        "Druid",
        "Starry Wisp",
        level,
        8,
        range_feet,
        flat_damage=potent,
        extra_note=extra_note,
    )


def _druid_true_strike_crossbow(level: int) -> DamageRoutine:
    category: DprCategory = "ranged_sustained"
    radiant_dice = _cantrip_dice(level) - 1
    primal_strike_dice = 2 if level >= 15 else 1 if level >= 7 else 0
    damage = [_dice(1, 10, "heavy crossbow")]
    if radiant_dice:
        damage.append(_dice(radiant_dice, 6, "True Strike"))
    if primal_strike_dice:
        damage.append(_dice(primal_strike_dice, 8, "Primal Strike"))
    return DamageRoutine(
        name=f"Druid {level} Sage Warden True Strike Heavy Crossbow Sustained",
        burst_window="sustained",
        recovery="at_will",
        range_band="ranged 100 ft normal range",
        setup="none after character-build choices and equipment purchase",
        events=(
            AttackEvent(
                name="True Strike heavy crossbow attack",
                count=1,
                attack_bonus=_pb(level) + _ability_mod(level),
                damage=tuple(damage),
                flat_damage=_ability_mod(level),
                target_ac=_target_ac(level, category),
            ),
        ),
        category=category,
        level=level,
        resources=("1 crossbow bolt",),
        notes=(
            "The ordinary Sage background supplies Magic Initiate (Wizard); the feat selects Wisdom and True Strike.",
            "Warden supplies martial-weapon proficiency; the ranged Heavy property still requires Dexterity 13 to avoid Disadvantage.",
            "At level 7 the Primal Strike branch of Elemental Fury adds 1d8 to one weapon hit on the Druid's turn, improving to 2d8 at level 15.",
            "Choosing Primal Strike permanently gives up Potent Spellcasting and its level-15 cantrip-range improvement.",
            "A two-handed heavy-crossbow attack cannot receive the Shield's AC benefit during the shot.",
        ),
        option_name="Druid",
        execution=_execution(
            (_round(1, actions=("Cast True Strike and make its heavy crossbow attack",), action_types=("magic",)),),
            preparation_time="Sage background, Wisdom Magic Initiate (Wizard), True Strike, Warden, Primal Strike, and Dexterity 13 selected at character creation; heavy crossbow and bolts acquired",
            resources=(
                _resource(
                    "Crossbow bolts",
                    "encounter_low_cost",
                    available=20,
                    kind="other",
                    pool="carried crossbow bolts",
                ),
            ),
            target_access="one target within the heavy crossbow's 100-foot normal range",
            failure_points=(
                "the spell-granted weapon attack misses",
                "cover or range prevents the attack",
                "bolts run out",
                "the build lacks Dexterity 13 and suffers the Heavy weapon Disadvantage",
            ),
        ),
    )


def _druid_shapechange_adult_gold_dragon() -> DamageRoutine:
    """Conditional XMM ceiling with every Shapechange and legendary-action cost exposed."""

    level = 17
    category: DprCategory = "close_sustained"
    rend_damage = (
        _dice(2, 8, "Adult Gold Dragon Rend slashing"),
        _dice(1, 8, "Adult Gold Dragon Rend fire"),
    )
    return DamageRoutine(
        name="Druid 17 Shapechange Adult Gold Dragon Three-Round Conditional Ceiling",
        burst_window="sustained",
        recovery="long_rest",
        range_band="close 10-ft reach",
        setup="round 1 Magic action casts Shapechange; legendary Pounce actions deal the first damage later in that round",
        events=(
            AttackEvent(
                name="round 1 legendary Pounce Rend attacks",
                count=3,
                attack_bonus=14,
                damage=rend_damage,
                flat_damage=8,
                target_ac=_target_ac(level, category),
                round_number=1,
            ),
            AttackEvent(
                name="round 2 Multiattack and legendary Pounce Rend attacks",
                count=6,
                attack_bonus=14,
                damage=rend_damage,
                flat_damage=8,
                target_ac=_target_ac(level, category),
                round_number=2,
            ),
            AttackEvent(
                name="round 3 Multiattack and legendary Pounce Rend attacks",
                count=6,
                attack_bonus=14,
                damage=rend_damage,
                flat_damage=8,
                target_ac=_target_ac(level, category),
                round_number=3,
            ),
        ),
        category=category,
        level=level,
        resources=(
            "1 level-9 spell slot",
            "Concentration for three rounds",
            "jade circlet worth at least 1,500 GP (not consumed)",
        ),
        notes=(
            "This is a condition ceiling, not an ordinary default: the Druid must previously have seen an Adult Gold Dragon and the table must use its current XMM stat block.",
            "Shapechange replaces the Druid's game statistics with the form's stat block while retaining the Druid's Spellcasting feature; this route uses only Rend and Pounce, not the dragon's own spells, breath, or nested Shapechange.",
            "Round 1 spends the Druid's normal action on Shapechange and assumes three other creatures take turns before the Druid's next turn, allowing three separately timed legendary Pounce actions.",
            "Rounds 2-3 use one Multiattack action for three Rends and three legendary Pounce actions for three more Rends; legendary actions cannot be dumped together on the Druid's turn.",
            "The form's 243 temporary Hit Points and Legendary Resistance protect delivery but are not converted into damage here.",
        ),
        option_name="Druid",
        variant="condition_ceiling",
        exclude_from_calibration=True,
        execution=_execution(
            (
                _round(
                    1,
                    actions=(
                        "Cast Shapechange and assume Adult Gold Dragon form",
                        "Legendary Pounce after another creature's turn",
                        "Legendary Pounce after a second creature's turn",
                        "Legendary Pounce after a third creature's turn",
                    ),
                    action_types=("magic", "attack", "attack", "attack"),
                    extra_action_sources=(
                        "Adult Gold Dragon legendary action 1",
                        "Adult Gold Dragon legendary action 2",
                        "Adult Gold Dragon legendary action 3",
                    ),
                    extra_action_allowed_types=(("attack",), ("attack",), ("attack",)),
                    movement="each Pounce may move up to half the dragon form's Speed before its Rend",
                    notes=("the three legendary actions occur after three distinct other-creature turns",),
                ),
                _round(
                    2,
                    actions=(
                        "Adult Gold Dragon Multiattack for three Rend attacks",
                        "Legendary Pounce after another creature's turn",
                        "Legendary Pounce after a second creature's turn",
                        "Legendary Pounce after a third creature's turn",
                    ),
                    action_types=("attack", "attack", "attack", "attack"),
                    extra_action_sources=(
                        "Adult Gold Dragon legendary action 1",
                        "Adult Gold Dragon legendary action 2",
                        "Adult Gold Dragon legendary action 3",
                    ),
                    extra_action_allowed_types=(("attack",), ("attack",), ("attack",)),
                    movement="maintain 10-foot reach; each Pounce may move up to half Speed",
                    notes=("Multiattack produces three Rends; each legendary Pounce produces one",),
                ),
                _round(
                    3,
                    actions=(
                        "Adult Gold Dragon Multiattack for three Rend attacks",
                        "Legendary Pounce after another creature's turn",
                        "Legendary Pounce after a second creature's turn",
                        "Legendary Pounce after a third creature's turn",
                    ),
                    action_types=("attack", "attack", "attack", "attack"),
                    extra_action_sources=(
                        "Adult Gold Dragon legendary action 1",
                        "Adult Gold Dragon legendary action 2",
                        "Adult Gold Dragon legendary action 3",
                    ),
                    extra_action_allowed_types=(("attack",), ("attack",), ("attack",)),
                    movement="maintain 10-foot reach; each Pounce may move up to half Speed",
                    notes=("Multiattack produces three Rends; each legendary Pounce produces one",),
                ),
            ),
            damage_rounds=3,
            preparation_time="selected during the preceding Long Rest; Adult Gold Dragon previously seen; 1,500+ GP jade circlet acquired",
            duration="Shapechange lasts up to 1 hour with Concentration",
            concentration=True,
            resources=(
                _resource(
                    "Level-9 spell slot",
                    "long_rest",
                    available=1,
                    timing="setup",
                    kind="spell_slot",
                    pool="Level-9 spell slots",
                ),
                _resource(
                    "Jade circlet worth at least 1,500 GP",
                    "at_will",
                    available=1,
                    timing="setup",
                    kind="item",
                    pool="carried nonconsumable spell components",
                ),
            ),
            target_access="one target remains within the Huge dragon form's 10-foot reach across fifteen attacks, with at least three other-creature turns available in every round",
            failure_points=(
                "the Druid has never seen an Adult Gold Dragon",
                "the current XMM stat block or its legendary actions are not available at the table",
                "the Huge form does not fit in the encounter space",
                "fewer than three other creatures take turns between the Druid's turns",
                "the target leaves 10-foot reach despite Pounce movement",
                "Shapechange is Counterspelled, Dispelled, suppressed, or loses Concentration",
                "the level-9 spell slot or 1,500+ GP jade circlet is unavailable",
                "one or more Rend attacks miss or the target resists the damage",
            ),
        ),
    )


def _wizard_shapechange_adult_gold_dragon() -> DamageRoutine:
    """Wizard copy of the same source-audited conditional Shapechange ceiling."""

    base = _druid_shapechange_adult_gold_dragon()
    assert base.execution is not None
    return replace(
        base,
        name="Wizard 17 Shapechange Adult Gold Dragon Three-Round Conditional Ceiling",
        notes=tuple(note.replace("Druid", "Wizard") for note in base.notes)
        + (
            "Shapechange must be recorded in the Wizard's spellbook and prepared after the preceding Long Rest; ordinary access to the spell does not guarantee prior sight of this monster form.",
        ),
        option_name="Wizard",
        execution=replace(
            base.execution,
            preparation_time="Shapechange recorded in the spellbook and selected during the preceding Long Rest; Adult Gold Dragon previously seen; 1,500+ GP jade circlet acquired",
            failure_points=tuple(
                point.replace("Druid", "Wizard") for point in base.execution.failure_points
            ),
        ),
    )


def _wizard_fire_bolt(level: int) -> DamageRoutine:
    return _at_will_attack_cantrip("Wizard", "Fire Bolt", level, 10, 120)


def _wizard_true_strike(level: int) -> DamageRoutine:
    """At-will close fallback using the Wizard's starting quarterstaff."""

    category: DprCategory = "close_sustained"
    radiant_dice = _cantrip_dice(level) - 1
    damage = [_dice(1, 8, "two-handed quarterstaff")]
    if radiant_dice:
        damage.append(_dice(radiant_dice, 6, "True Strike radiant"))
    events = tuple(
        AttackEvent(
            name=f"Wizard True Strike quarterstaff attack R{number}",
            count=1,
            attack_bonus=_pb(level) + _ability_mod(level),
            damage=tuple(damage),
            flat_damage=_ability_mod(level),
            target_ac=_target_ac(level, category),
            round_number=number,
        )
        for number in range(1, 4)
    )
    rounds = tuple(
        _round(
            number,
            actions=("Cast True Strike and make its two-handed quarterstaff attack",),
            action_types=("magic",),
        )
        for number in range(1, 4)
    )
    return DamageRoutine(
        name=f"Wizard {level} True Strike Quarterstaff Three-Round Melee",
        burst_window="sustained",
        recovery="at_will",
        range_band="close 5 ft",
        setup="none; each Magic action casts True Strike and makes its embedded weapon attack",
        events=events,
        category=category,
        level=level,
        resources=(),
        notes=(
            "The starting quarterstaff is a proficient Simple weapon worth at least 1 CP, so it supplies True Strike's material component without an item ceiling.",
            "True Strike uses Intelligence for the attack and damage rolls and adds its level-based Radiant dice once; the quarterstaff is held in two hands for 1d8.",
            "The base Wizard has neither Extra Attack nor Weapon Mastery. True Strike takes the Magic action, so it produces exactly one weapon attack each turn.",
            "This route spends no slot and requires no Concentration or precombat action, but it places an unarmored d6 caster within 5 feet and competes with the Wizard's stronger control and ranged actions.",
        ),
        option_name="Wizard",
        execution=_execution(
            rounds,
            damage_rounds=3,
            preparation_time="True Strike selected as a Wizard cantrip; starting quarterstaff in hand",
            duration="each True Strike is instantaneous",
            target_access="one target remains within 5 feet for each of three spell-granted quarterstaff attacks",
            failure_points=(
                "one or more spell-granted weapon attacks miss",
                "the target leaves 5-foot reach or the Wizard cannot safely enter it",
                "the quarterstaff is unavailable or cannot be wielded with two hands",
                "opportunity attacks or enemy focus punish the d6, unarmored base caster",
                "radiant resistance or immunity applies when the Radiant damage option is chosen",
            ),
        ),
    )


def _wizard_shadow_blade(level: int) -> DamageRoutine:
    """Cold-start Shadow Blade with fixed Dexterity and no lighting Advantage."""

    category: DprCategory = "close_sustained"
    slot_level, available, damage_dice = {
        4: (2, 3, 2),
        5: (3, 2, 3),
        11: (5, 2, 4),
        17: (7, 1, 5),
    }[level]
    events = tuple(
        AttackEvent(
            name=f"Wizard Shadow Blade (幽影刃) melee attack R{number}",
            count=1,
            attack_bonus=_pb(level) + 2,
            damage=(_dice(damage_dice, 8, "Shadow Blade (幽影刃) psychic"),),
            flat_damage=2,
            target_ac=_target_ac(level, category),
            round_number=number,
        )
        for number in range(1, 4)
    )
    rounds = tuple(
        _round(
            number,
            actions=("Attack once with Shadow Blade (幽影刃)",),
            action_types=("attack",),
            bonus_actions=(f"Cast Shadow Blade (幽影刃) with a level-{slot_level} slot",)
            if number == 1
            else (),
        )
        for number in range(1, 4)
    )
    recovery_note = (
        f"Arcane Recovery can restore one expended level-{slot_level} slot after a Short Rest once per Long Rest at this level, but it does not reduce the in-encounter cost."
        if slot_level <= 5
        else "Arcane Recovery cannot restore the modeled level-7 slot because it never restores a slot of level 6 or higher."
    )
    return DamageRoutine(
        name=f"Wizard {level} Shadow Blade (幽影刃) {slot_level} Three-Round Melee",
        burst_window="sustained",
        recovery="long_rest",
        range_band="close 5 ft",
        setup="round 1 Bonus Action casts Shadow Blade (幽影刃); the same-turn action makes one weapon attack",
        events=events,
        category=category,
        level=level,
        resources=(f"1 level-{slot_level} spell slot", "Concentration for three rounds"),
        notes=(
            f"A level-{slot_level} slot is the least costly slot that supplies {damage_dice}d8 at this sample level; no slot is burned at a no-improvement breakpoint.",
            "The attack uses fixed Dexterity 14 (+2), not Intelligence. The base Wizard has no Extra Attack and therefore makes one weapon attack per action.",
            "No dim-light or darkness Advantage is assumed; that conditional lighting ceiling is not folded into the default route.",
            "The conjured blade has no listed monetary value, so it is not assumed to satisfy True Strike's weapon-worth material requirement.",
            "The round-1 Bonus Action cast expends one slot and uses Concentration; the same-turn Attack action is legal because it does not cast another spell.",
            "The Wizard can change this preparation after a Long Rest, but the spell must be in the spellbook and actually prepared before the encounter.",
            recovery_note,
            "This is a mathematical weapon fallback, not evidence that the unarmored base Wizard safely owns a durable melee role.",
        ),
        option_name="Wizard",
        execution=_execution(
            rounds,
            damage_rounds=3,
            preparation_time="Shadow Blade (幽影刃) recorded in the spellbook and selected during the preceding Long Rest; Dexterity 14 assumed",
            duration="Shadow Blade (幽影刃) lasts up to 1 minute with Concentration",
            concentration=True,
            resources=(
                _resource(
                    f"Level-{slot_level} spell slot",
                    "long_rest",
                    available=available,
                    timing="setup",
                    kind="spell_slot",
                    pool=f"Level-{slot_level} spell slots",
                ),
            ),
            target_access="one target remains within 5 feet for one Shadow Blade melee attack on each of three turns",
            failure_points=(
                "Concentration is broken and the conjured weapon disappears",
                "the target leaves 5-foot reach or the Wizard cannot safely enter it",
                "the fixed-Dexterity weapon attacks miss",
                "psychic resistance or immunity applies",
                "the required spell slot is unavailable or needed for a stronger caster function",
                "opportunity attacks or enemy focus punish the d6, unarmored base caster",
            ),
        ),
    )


def _wizard_polymorph_giant_ape() -> DamageRoutine:
    """Level-7 self-Polymorph into the current XMM Giant Ape, paid in round 1."""

    level = 7
    category: DprCategory = "close_sustained"
    events = tuple(
        AttackEvent(
            name=f"XMM Giant Ape (巨猿) Multiattack Fists R{number}",
            count=2,
            attack_bonus=9,
            damage=(_dice(3, 10, "XMM Giant Ape (巨猿) Fist bludgeoning"),),
            flat_damage=6,
            target_ac=_target_ac(level, category),
            round_number=number,
        )
        for number in (2, 3)
    )
    rounds = (
        _round(
            1,
            actions=("Cast Polymorph (变形术) on self and assume XMM Giant Ape (巨猿) form",),
            action_types=("magic",),
            movement="the Huge form must have a legal space before it can approach a target",
            notes=("The Wizard chooses to fail the Wisdom save without rolling under the XPHB saving-throw rule.",),
        ),
        _round(
            2,
            actions=("Use XMM Giant Ape Multiattack for two Fist attacks",),
            action_types=("attack",),
            movement="maintain the Huge form's 10-foot Fist reach",
        ),
        _round(
            3,
            actions=("Use XMM Giant Ape Multiattack for two Fist attacks",),
            action_types=("attack",),
            movement="maintain the Huge form's 10-foot Fist reach",
        ),
    )
    return DamageRoutine(
        name="Wizard 7 Polymorph (变形术) XMM Giant Ape (巨猿) Three-Round Cold-Start Melee",
        burst_window="setup_amortized",
        recovery="long_rest",
        range_band="Huge form; close 10-ft reach",
        setup="round 1 Magic action and level-4 slot cast Polymorph on self; rounds 2-3 use Giant Ape Multiattack",
        events=events,
        category=category,
        level=level,
        resources=("1 level-4 spell slot", "Concentration for three rounds"),
        notes=(
            "A level-7 character is a legal CR-7 Polymorph target, and XMM Giant Ape is a CR-7 Beast; Polymorph does not require the caster to have seen the chosen Beast.",
            "The general XPHB saving-throw rule lets the self-target choose to fail without rolling, so no enemy-save or willing-target assumption is added to the damage calculation.",
            "Round 1 spends the Wizard's Magic action and only level-4 slot and deals no modeled damage. Rounds 2-3 each use the Giant Ape's Multiattack for two +9 Fists listed as 22 (3d10 + 6) Bludgeoning damage on a hit; the calculator uses the exact 22.5 dice expectation rather than the stat block's rounded display average.",
            "Polymorph supplies 168 Temporary Hit Points but replaces the Wizard's game statistics with AC 12 and the XMM Giant Ape stat block. Damage to those Temporary Hit Points can still force Concentration saves, and losing all of them ends the spell.",
            "The Huge form needs a legal 15-by-15-foot space and 10-foot target access. It cannot speak or cast spells, and its merged gear cannot be used or provide any benefit while transformed.",
            "The spell must be recorded in the Wizard's spellbook and prepared after the preceding Long Rest. A spellcasting focus can replace the unpriced caterpillar-cocoon component at casting time.",
            "Arcane Recovery can restore one expended level-4 slot after a Short Rest once per Long Rest at Wizard 7, but it does not reduce the action, slot, or Concentration cost of this encounter.",
            "This is a default executable close-role route at levels 7-10, not a prestarted peak: its first payoff is round 2 and it gives up the Wizard's spellcasting and ordinary equipment for the form's melee package.",
        ),
        option_name="Wizard",
        execution=_execution(
            rounds,
            combat_setup_rounds=1,
            damage_rounds=3,
            preparation_time="Polymorph (变形术) recorded in the spellbook and selected during the preceding Long Rest; spellcasting focus or caterpillar cocoon available",
            duration="Polymorph lasts up to 1 hour with Concentration, ending early if its 168 Temporary Hit Points are depleted",
            concentration=True,
            resources=(
                _resource(
                    "Level-4 spell slot: Polymorph (变形术)",
                    "long_rest",
                    available=1,
                    timing="setup",
                    kind="spell_slot",
                    round_number=1,
                    pool="Level-4 spell slots",
                ),
            ),
            target_access="the Huge Giant Ape form has a legal space and one target remains within its 10-foot reach for four Fist attacks across rounds 2-3",
            failure_points=(
                "Polymorph is Counterspelled, Dispelled, suppressed, or loses Concentration before the two attack turns finish",
                "the AC-12 form is hit and fails a resulting Concentration save",
                "the 168 Temporary Hit Points are depleted and the spell ends",
                "the Huge form does not fit in the encounter space or cannot reach the target",
                "the target leaves 10-foot reach, flies away, or otherwise denies melee access",
                "the only level-4 slot is unavailable or reserved for another Wizard function",
                "one or more Fist attacks miss or the target resists Bludgeoning damage",
                "the encounter ends before round 2 and the setup never pays off",
            ),
        ),
    )


def _wizard_otherworldly_guise(level: int) -> DamageRoutine:
    """TCE compatibility route with cold-start two-attack action economy."""

    if level not in (11, 17):
        raise ValueError("Tasha's Otherworldly Guise route is sampled only at levels 11 and 17")
    category: DprCategory = "close_sustained"
    events = tuple(
        AttackEvent(
            name=f"Wizard Tasha's Otherworldly Guise quarterstaff attacks R{number}",
            count=2,
            attack_bonus=_pb(level) + _ability_mod(level),
            damage=(_dice(1, 8, "two-handed quarterstaff"),),
            flat_damage=_ability_mod(level),
            target_ac=_target_ac(level, category),
            round_number=number,
        )
        for number in range(1, 4)
    )
    rounds = tuple(
        _round(
            number,
            actions=("Use the Attack action for two two-handed quarterstaff attacks",),
            action_types=("attack",),
            bonus_actions=("Cast Tasha's Otherworldly Guise (塔莎超凡形态) with a level-6 slot",)
            if number == 1
            else (),
        )
        for number in range(1, 4)
    )
    return DamageRoutine(
        name=f"Wizard {level} Tasha's Otherworldly Guise (塔莎超凡形态) Quarterstaff Three-Round Melee",
        burst_window="sustained",
        recovery="long_rest",
        range_band="close 5 ft",
        setup="round 1 Bonus Action casts the guise; its granted Attack action supplies two same-turn attacks",
        events=events,
        category=category,
        level=level,
        resources=(
            "1 level-6 spell slot",
            "Concentration for three rounds",
            "nonconsumed 500 GP engraved material component",
        ),
        notes=(
            "Tasha's Otherworldly Guise makes every weapon attack magical and lets the Wizard use Intelligence for its attack and damage rolls.",
            "The spell lets the Attack action make two attacks and does not stack with Extra Attack; the base Wizard has neither Extra Attack nor Weapon Mastery.",
            "Round 1 pays the Bonus Action level-6 cast and still takes the granted two-attack action. No precombat cast is assumed.",
            "True Strike takes a separate Magic action and cannot replace one of these attacks on the base Wizard chassis; no subclass cantrip-replacement feature is imported.",
            "The 500 GP object engraved with an Outer Planes symbol is required but not consumed, and a spellcasting focus cannot replace the costly component.",
            "The spell must be in the Wizard's spellbook and prepared after a Long Rest. Arcane Recovery cannot restore its level-6 slot.",
            "The +2 AC, 40-foot Fly Speed, and selected immunities improve delivery, but Concentration and close contact remain real failure points.",
        ),
        option_name="Wizard",
        execution=_execution(
            rounds,
            damage_rounds=3,
            preparation_time="Tasha's Otherworldly Guise (塔莎超凡形态) recorded in the spellbook and selected during the preceding Long Rest; starting quarterstaff and nonconsumed 500 GP engraved object acquired",
            duration="Tasha's Otherworldly Guise lasts up to 1 minute with Concentration",
            concentration=True,
            resources=(
                _resource(
                    "Level-6 spell slot",
                    "long_rest",
                    available=1,
                    timing="setup",
                    kind="spell_slot",
                    pool="Level-6 spell slots",
                ),
                _resource(
                    "500 GP object engraved with a symbol of the Outer Planes",
                    "reusable",
                    available=1,
                    timing="setup",
                    kind="item",
                    pool="Tasha's Otherworldly Guise material component",
                ),
            ),
            target_access="one target remains within 5 feet for six quarterstaff attacks across three turns",
            failure_points=(
                "Concentration is broken and the two-attack action, Intelligence weapon attacks, defenses, and flight end",
                "the only level-6 slot is unavailable or reserved for a stronger Wizard spell",
                "the required nonconsumed 500 GP engraved object was not acquired or is inaccessible",
                "one or more weapon attacks miss",
                "the target leaves 5-foot reach or the Wizard cannot safely remain in contact",
                "enemy focus or forced movement disrupts the close-range plan",
            ),
        ),
    )


def _wizard_cme_scorching_ray_slot_dump(level: int) -> DamageRoutine:
    """Three-round cold start with exact high-slot accounting and no prebuff."""

    if level == 11:
        cme_slot = 6
        cme_dice = 4
        ray_slots = (5, 5)
        ray_counts = (6, 6)
        ray_available = (2, 2)
    elif level == 17:
        cme_slot = 9
        cme_dice = 7
        ray_slots = (8, 7)
        ray_counts = (9, 8)
        ray_available = (1, 1)
    else:
        raise ValueError("Wizard CME slot-dump route is sampled only at levels 11 and 17")

    category: DprCategory = "close_burst"
    events = tuple(
        AttackEvent(
            name=f"Round {round_number} Scorching Ray {slot_level} with CME {cme_slot}",
            count=ray_count,
            attack_bonus=_pb(level) + _ability_mod(level),
            damage=(
                _dice(2, 6, "Scorching Ray fire"),
                _dice(cme_dice, 8, f"CME{cme_slot}"),
            ),
            target_ac=_target_ac(level, category),
            round_number=round_number,
        )
        for round_number, slot_level, ray_count in zip((2, 3), ray_slots, ray_counts)
    )
    rounds = (
        _round(1, actions=(f"Cast CME{cme_slot}",), action_types=("magic",)),
        _round(2, actions=(f"Cast Scorching Ray{ray_slots[0]}",), action_types=("magic",)),
        _round(3, actions=(f"Cast Scorching Ray{ray_slots[1]}",), action_types=("magic",)),
    )
    ray_label = f"Scorching Ray {ray_slots[0]}/{ray_slots[1]}"
    recovery_note = (
        "After the encounter, Arcane Recovery can restore one of the two expended level-5 slots after a Short Rest once per Long Rest; it cannot restore the level-6 CME slot."
        if level == 11
        else "Arcane Recovery cannot restore any of the modeled level-7, level-8, or level-9 slots."
    )
    return DamageRoutine(
        name=f"Wizard {level} CME{cme_slot} + {ray_label} Three-Round Cold-Start Slot Dump",
        burst_window="setup_amortized",
        recovery="long_rest",
        range_band="close 15-foot emanation",
        setup="round 1 casts CME; rounds 2-3 spend separate Scorching Ray slots inside the scored window",
        events=events,
        category=category,
        level=level,
        resources=(
            f"1 level-{cme_slot} spell slot: CME",
            *(f"1 level-{slot_level} spell slot: Scorching Ray" for slot_level in ray_slots),
            "Concentration for three rounds",
        ),
        notes=(
            f"CME{cme_slot} adds {cme_dice}d8 only to attacks that hit a creature inside the Wizard's 15-foot Emanation; the two ray turns create {ray_counts[0]} and {ray_counts[1]} separate attacks.",
            "No precombat setup is assumed. Round 1 deals no modeled damage, so the result is averaged across all three combat rounds rather than presenting only the post-setup ray turns.",
            "Each round expends at most one spell slot, satisfying the 2024 one-spell-with-a-slot-per-turn rule.",
            "The route consumes three of the Wizard's highest daily slots and Concentration. Those slots cannot simultaneously power control, defense, movement, or a later encounter.",
            recovery_note,
            "Both spells must be recorded in the spellbook and prepared after the preceding Long Rest.",
            "The 120-foot ray range does not remove the CME limit: every scored target must remain within 15 feet of the Wizard, exposing the unarmored d6 caster to contact pressure.",
        ),
        option_name="Wizard",
        execution=_execution(
            rounds,
            combat_setup_rounds=1,
            damage_rounds=3,
            preparation_time="Conjure Minor Elementals and Scorching Ray recorded in the spellbook and selected during the preceding Long Rest; setup begins after initiative",
            duration="CME lasts up to 10 minutes with Concentration; both Scorching Ray casts are instantaneous",
            concentration=True,
            resources=(
                _resource(
                    f"Level-{cme_slot} spell slot: CME",
                    "long_rest",
                    available=1,
                    timing="setup",
                    kind="spell_slot",
                    round_number=1,
                    pool=f"Level-{cme_slot} spell slots",
                ),
                *tuple(
                    _resource(
                        f"Level-{slot_level} spell slot: Scorching Ray",
                        "long_rest",
                        available=available,
                        kind="spell_slot",
                        round_number=round_number,
                        pool=f"Level-{slot_level} spell slots",
                    )
                    for round_number, slot_level, available in zip((2, 3), ray_slots, ray_available)
                ),
            ),
            target_access="one or more targets survive the setup round and remain within the Wizard's 15-foot CME Emanation for every scored ray",
            failure_points=(
                "Concentration is broken before or during either ray turn",
                "the encounter ends or every useful target dies before the setup pays off",
                "targets remain outside the 15-foot Emanation or force the Wizard away",
                "one or more separate ray attacks miss",
                "fire resistance or immunity applies to Scorching Ray and the chosen CME damage type is resisted or immune",
                "one of the three high-level spell slots is unavailable or reserved for another caster function",
                "enemy focus, forced movement, or opportunity attacks punish the d6, unarmored caster's close position",
            ),
        ),
    )


def _fighter_attack_count(level: int) -> int:
    if level >= 11:
        return 3
    return 2 if level >= 5 else 1


def _longbow_gwm_dex_mod(level: int, *, fighter: bool = False) -> int:
    if fighter:
        return {4: 3, 5: 3, 11: 5, 17: 5}[level]
    return {4: 3, 5: 3, 11: 4, 17: 5}[level]


def _fighter_longbow(level: int, *, action_surge: bool = False) -> DamageRoutine:
    category: DprCategory = "ranged_burst" if action_surge else "ranged_sustained"
    attacks = _fighter_attack_count(level) * (2 if action_surge else 1)
    dexterity = _longbow_gwm_dex_mod(level, fighter=True)
    actions = ("Attack with longbow", "Action Surge: Attack with longbow") if action_surge else ("Attack with longbow",)
    action_types = ("attack", "attack") if action_surge else ("attack",)
    ledger_resources = [
        _resource(
            "Arrows",
            "encounter_low_cost",
            amount=attacks,
            available=20,
            kind="other",
            pool="carried arrows",
        )
    ]
    resources = [f"{attacks} arrows"]
    if action_surge:
        ledger_resources.insert(
            0,
            _resource("Action Surge", "short_rest", available=2 if level >= 17 else 1),
        )
        resources.insert(0, "1 Action Surge")
    routine = DamageRoutine(
        name=f"Fighter {level} Longbow {'Action Surge Cold Start' if action_surge else 'Sustained'}",
        burst_window="cold_start" if action_surge else "sustained",
        recovery="short_rest" if action_surge else "at_will",
        range_band="ranged 150 ft normal range",
        setup="Action Surge is declared on the damage turn" if action_surge else "none",
        events=(
            AttackEvent(
                name="longbow attacks",
                count=attacks,
                attack_bonus=_pb(level) + dexterity + 2,
                damage=(_dice(1, 8, "longbow"),),
                flat_damage=dexterity + _pb(level),
                target_ac=_target_ac(level, category),
            ),
        ),
        category=category,
        level=level,
        resources=tuple(resources),
        notes=(
            "Archery Fighting Style is included; no magic weapon or subclass rider is assumed.",
            "Great Weapon Master adds PB damage to every Heavy longbow hit made as part of an Attack action.",
            "The feasible damage build pays the Str 13 feat prerequisite and uses Dex 17 at levels 4-5; Fighter extra feats reach Dex 20 by level 11.",
        ),
        option_name="Fighter",
        execution=_execution(
            (
                _round(
                    1,
                    actions=actions,
                    action_types=action_types,
                    extra_action_sources=("Action Surge",) if action_surge else (),
                    extra_action_allowed_types=(("attack", "other"),) if action_surge else (),
                ),
            ),
            resources=tuple(ledger_resources),
            target_access="one target within the longbow's 150-foot normal range; enough arrows are carried",
            failure_points=("weapon attacks miss", "cover or range denies a clean shot", "arrows run out"),
        ),
    )
    if level >= 13:
        return replace(
            routine,
            miss_advantage_sequence_events=(
                MissAdvantageSequenceEvent(
                    name="Fighter 13+ Studied Attacks",
                    trigger_event_names=tuple(event.name for event in routine.events),
                ),
            ),
            notes=routine.notes
            + (
                "Studied Attacks is modeled in declared attack order against one continuing target: a final miss grants Advantage to the next attack before the end of the Fighter's next turn; no pre-existing state is assumed.",
            ),
        )
    return routine


def _rogue_shortbow(level: int) -> DamageRoutine:
    category: DprCategory = "ranged_sustained"
    return DamageRoutine(
        name=f"Rogue {level} Steady Aim Shortbow Sustained",
        burst_window="sustained",
        recovery="at_will",
        range_band="ranged 80 ft normal range",
        setup="Steady Aim spends the bonus action before the shot",
        events=(
            AttackEvent(
                name="Steady Aim shortbow Sneak Attack",
                count=1,
                attack_bonus=_pb(level) + _ability_mod(level),
                advantage="advantage",
                damage=(
                    _dice(1, 6, "shortbow"),
                    _dice((level + 1) // 2, 6, "Sneak Attack"),
                ),
                flat_damage=_ability_mod(level),
                target_ac=_target_ac(level, category),
            ),
        ),
        category=category,
        level=level,
        resources=("1 arrow",),
        notes=(
            "Steady Aim supplies Advantage and therefore Sneak Attack while no source of Disadvantage applies; it is legal only if the Rogue has not moved during the turn, and it reduces Speed to 0 until the turn ends.",
            "Sneak Attack is applied once on this turn. No reaction/off-turn Sneak Attack, adjacent ally, subclass feature, magic weapon, or carried Vex state is assumed.",
            "The Bonus Action cannot also be used for Cunning Action, a Light-property attack, or Dual Wielder. The shortbow's Vex mastery has no same-turn follow-up attack here and no prior-round carry is credited.",
            "The full Sneak Attack pool is retained: no Cunning Strike or Devious Strike dice are spent on Poison, Trip, Withdraw, Daze, Obscure, or Knock Out.",
        ),
        option_name="Rogue",
        execution=_execution(
            (
                _round(
                    1,
                    actions=("Attack with shortbow",),
                    action_types=("attack",),
                    bonus_actions=("Steady Aim",),
                    movement="do not move before Steady Aim; Speed becomes 0 until the turn ends",
                    notes=(
                        "Steady Aim and the shortbow shot consume the Bonus Action and action respectively; no reaction attack is modeled.",
                    ),
                ),
            ),
            resources=(
                _resource("Arrows", "encounter_low_cost", available=20, kind="other", pool="carried arrows"),
            ),
            target_access="one target within 80 feet while the Rogue can remain stationary and no source of Disadvantage applies to the shot",
            failure_points=(
                "attack misses, losing all modeled damage for the turn",
                "movement during the turn before the shot prevents Steady Aim",
                "the Bonus Action is needed for Cunning Action or another feature",
                "a source of Disadvantage cancels Steady Aim's Advantage and removes the assumed Sneak Attack entry",
                "cover, line of sight, or range blocks the shot",
                "arrows run out",
            ),
        ),
    )


def _rogue_vex_nick_dual_wielder(level: int) -> DamageRoutine:
    """Optimized base-Rogue melee delivery with exact once-per-turn Sneak Attack."""

    category: DprCategory = "close_sustained"
    dexterity = _ability_mod(level)
    sneak_dice = (level + 1) // 2
    return DamageRoutine(
        name=f"Rogue {level} Vex Nick Dual Wielder Ally Sneak Attack Sustained",
        burst_window="sustained",
        recovery="at_will",
        range_band="close 5 ft",
        setup="start with shortsword and scimitar drawn; an adjacent non-incapacitated ally supplies Sneak Attack eligibility",
        vex_sequence_events=(
            VexSequenceEvent(
                name="Shortsword Vex, Nick scimitar, and Dual Wielder rapier with first-hit Sneak Attack",
                attack_bonus=_pb(level) + dexterity,
                target_ac=_target_ac(level, category),
                attack_profiles=(
                    VexAttackProfile(
                        name="Vex shortsword",
                        kind="vex",
                        damage=(_dice(1, 6, "shortsword"),),
                        flat_damage=dexterity,
                    ),
                    VexAttackProfile(
                        name="Nick scimitar",
                        kind="other",
                        damage=(_dice(1, 6, "scimitar"),),
                    ),
                    VexAttackProfile(
                        name="Dual Wielder rapier",
                        kind="other",
                        damage=(_dice(1, 8, "rapier"),),
                    ),
                ),
                first_hit_rider=VexFirstHitRider(
                    name="Sneak Attack on the first qualifying hit this turn",
                    damage=(_dice(sneak_dice, 6, "Sneak Attack"),),
                    eligibility="any_hit",
                ),
                rounds=(
                    VexSequenceRound(
                        1,
                        (
                            "Vex shortsword",
                            "Nick scimitar",
                            "Dual Wielder rapier",
                        ),
                    ),
                ),
            ),
        ),
        category=category,
        level=level,
        resources=(
            "Dual Wielder feat",
            "Shortsword Vex mastery",
            "Scimitar Nick mastery",
            "three physical weapons: shortsword, scimitar, rapier",
            "adjacent non-incapacitated ally",
        ),
        notes=(
            "Attack order and hands are explicit: begin with shortsword and scimitar drawn; attack with the shortsword and stow it after that Attack-action attack; make the Light extra attack with the scimitar as part of the Attack action through Nick, then draw the rapier after that attack; use the Bonus Action for the Dual Wielder rapier attack.",
            "Two physical weapons are sufficient for a lower-die version because the same scimitar can make both extra attacks. The optimized d8 rapier claim modeled here requires three physical weapons; the two Attack-action attacks provide the stow/draw windows, so no free precombat swap is assumed.",
            "Only the ordinary shortsword attack adds Dexterity to damage. The Nick Light-property extra attack and the Dual Wielder extra attack both have flat damage 0 because base Rogue has no Two-Weapon Fighting style.",
            "A shortsword hit grants Vex Advantage only to the immediately following Nick scimitar attack. That attack consumes the state whether it hits or misses and cannot recreate it; the final rapier attack is normal.",
            "One of the Rogue's allies within 5 feet of the target, provided that ally isn't Incapacitated, makes the first landed Finesse attack eligible for Sneak Attack without relying on Vex. Sneak Attack is used at most once on this turn and doubles its dice only if that triggering hit is a critical hit.",
            "No reaction/off-turn Sneak Attack, subclass feature, magic item, prior Vex state, or external Advantage is included. The reaction remains unspent for Uncanny Dodge or an opportunity attack, but neither adds damage here.",
            "The full Sneak Attack pool is retained. Cunning Strike and Devious Strike would remove their 1d6, 2d6, 3d6, or 6d6 costs before rolling damage; none is purchased in this pure-DPR row.",
            "Dual Wielder raises starting Dexterity 17 to 18 at level 4; the level-8 Ability Score Improvement reaches Dexterity 20. The route commits the level-4 feat, both Weapon Mastery choices, the Bonus Action, both hands during the sequence, and three mundane weapons.",
        ),
        option_name="Rogue",
        execution=_execution(
            (
                _round(
                    1,
                    actions=(
                        "Attack: Vex shortsword, then Nick Light-property scimitar extra attack",
                    ),
                    action_types=("attack",),
                    bonus_actions=("Dual Wielder rapier extra attack",),
                    movement="reach and remain within 5 feet of the target while the qualifying ally remains within 5 feet of it",
                    notes=(
                        "Start shortsword plus scimitar drawn; stow shortsword after its attack and draw rapier after the Nick attack.",
                        "Nick and Dual Wielder each grant a separate extra attack, but neither extra attack adds Dexterity damage without Two-Weapon Fighting.",
                        "Sneak Attack attaches to the first hit only; no reaction attack or second Sneak Attack is modeled.",
                    ),
                ),
            ),
            preparation_time="Dual Wielder selected at level 4; shortsword Vex and scimitar Nick selected after a Long Rest; shortsword, scimitar, and rapier acquired and drawn as stated before the turn",
            duration="one repeatable attack turn while target and ally access persist",
            target_access="one target within 5 feet, no Disadvantage on the attacks, and one of the Rogue's non-incapacitated allies within 5 feet of that target",
            failure_points=(
                "all three attacks miss, or early misses delay and can lose Sneak Attack",
                "the qualifying ally is absent, more than 5 feet from the target, or incapacitated",
                "Disadvantage prevents the adjacent-creature Sneak Attack condition",
                "the target cannot be reached or retained within 5 feet",
                "the Bonus Action is needed for Cunning Action, Steady Aim, or another feature",
                "a required weapon is unavailable, disarmed, or the equip/stow sequence is obstructed",
            ),
        ),
    )


def _monk_thrown_dagger(level: int) -> DamageRoutine:
    category: DprCategory = "ranged_sustained"
    attack_action_attacks = 2 if level >= 5 else 1
    daggers_committed = attack_action_attacks + 1
    die_sides = {4: 6, 5: 8, 11: 10, 17: 12}[level]
    return DamageRoutine(
        name=f"Monk {level} Martial Arts Thrown Dagger Sustained",
        burst_window="sustained",
        recovery="at_will",
        range_band="ranged 20 ft normal thrown range",
        setup="none; one dagger is readied by the free object interaction when needed, and later daggers are equipped during Attack-action attacks",
        events=(
            AttackEvent(
                name="Attack-action Martial Arts thrown daggers",
                count=attack_action_attacks,
                attack_bonus=_pb(level) + _ability_mod(level),
                damage=(_dice(1, die_sides, "Martial Arts dagger"),),
                flat_damage=_ability_mod(level),
                target_ac=_target_ac(level, category),
            ),
            AttackEvent(
                name="Light-property bonus-action thrown dagger",
                count=1,
                attack_bonus=_pb(level) + _ability_mod(level),
                damage=(_dice(1, die_sides, "Martial Arts dagger"),),
                flat_damage=0,
                target_ac=_target_ac(level, category),
            ),
        ),
        category=category,
        level=level,
        resources=(
            f"{daggers_committed} carried daggers committed before retrieval",
            "12 purchased daggers for a four-round supply (24 gp, 12 lb)",
        ),
        notes=(
            "A dagger is a Simple Melee Weapon, so its thrown attack can use the Martial Arts die.",
            "The 2024 Light property supplies one different-dagger Bonus Action attack; it does not add the ability modifier to that attack's damage.",
            "This ranged fallback cannot use the Monk's Bonus Unarmed Strike or Flurry at range, and the Light attack consumes the same Bonus Action as those features, Patient Defense, and Step of the Wind.",
            "Martial Arts requires the Monk to wear no armor, wield no shield, and wield only Monk weapons.",
            "Empowered Strikes applies to Unarmed Strikes, not these weapon attacks; ordinary daggers still deal Piercing damage at levels 6+.",
        ),
        option_name="Monk",
        execution=_execution(
            (
                _round(
                    1,
                    actions=("Attack and throw daggers",),
                    action_types=("attack",),
                    bonus_actions=("Light-property attack with a different dagger",),
                ),
            ),
            resources=(
                _resource(
                    "Thrown daggers",
                    "encounter_low_cost",
                    amount=daggers_committed,
                    available=12,
                    kind="other",
                    pool="carried daggers",
                ),
            ),
            preparation_time="buy and carry 12 daggers (24 gp, 12 lb) for four full rounds; when empty-handed, use the turn's free object interaction for the first dagger, then equip later different daggers before or after Attack-action attacks",
            target_access="one target 10-20 feet away, a clear attack line, no hostile creature within 5 feet, and Martial Arts eligibility (no armor or shield; only Monk weapons wielded)",
            failure_points=(
                "attacks miss",
                "target is beyond 20 feet",
                "a hostile creature within 5 feet imposes Disadvantage on the ranged attacks",
                "cover or an obstructed attack line",
                "armor, a shield, or a non-Monk weapon disables Martial Arts eligibility",
                "the Bonus Action is needed for another Monk feature",
                "carried daggers are exhausted before retrieval",
            ),
        ),
    )


def _monk_unarmed(level: int, *, flurry: bool = False) -> DamageRoutine:
    category: DprCategory = "close_burst" if flurry else "close_sustained"
    attack_action_attacks = 2 if level >= 5 else 1
    bonus_action_attacks = 3 if flurry and level >= 10 else 2 if flurry else 1
    attacks = attack_action_attacks + bonus_action_attacks
    die_sides = {4: 6, 5: 8, 11: 10, 17: 12}[level]
    mode = "Flurry of Blows" if flurry else "Bonus Unarmed Strike"
    return DamageRoutine(
        name=f"Monk {level} Unarmed {mode} {'Burst' if flurry else 'Sustained'}",
        burst_window="cold_start" if flurry else "sustained",
        recovery="short_rest" if flurry else "at_will",
        range_band="close 5 ft",
        setup="none; the target is reached with normal movement after initiative",
        events=(
            AttackEvent(
                name=f"{attacks} Martial Arts Unarmed Strikes",
                count=attacks,
                attack_bonus=_pb(level) + _ability_mod(level),
                damage=(_dice(1, die_sides, "Martial Arts Unarmed Strike"),),
                flat_damage=_ability_mod(level),
                target_ac=_target_ac(level, category),
            ),
        ),
        category=category,
        level=level,
        resources=("1 Focus Point",) if flurry else (),
        notes=tuple(
            note
            for note in (
                "Martial Arts requires the Monk to wear no armor, wield no shield, and wield only Monk weapons.",
                "No Stunning Strike, Grapple, Shove, subclass rider, magic item, or pre-existing Advantage is included.",
                "The Bonus Action cannot also be used for Patient Defense, Step of the Wind, or another Bonus Action feature.",
                "Flurry spends 1 Focus Point after initiative; Focus equals Monk level and fully recovers on a Short or Long Rest."
                if flurry
                else "The single Bonus Unarmed Strike is at will and spends no Focus Point.",
                "At level 10+, Heightened Focus raises Flurry from two to three Unarmed Strikes."
                if flurry and level >= 10
                else "",
                "Uncanny Metabolism can refill Focus once per Long Rest on initiative; Perfect Focus at level 15 only raises a qualifying pool of 0-3 points to 4."
                if flurry
                else "",
                "At level 6+, Empowered Strikes can change these Unarmed Strikes to Force damage.",
            )
            if note
        ),
        option_name="Monk",
        execution=_execution(
            (
                _round(
                    1,
                    actions=("Attack action with Unarmed Strikes",),
                    action_types=("attack",),
                    bonus_actions=(mode,),
                    movement="move into 5-foot reach with normal movement",
                ),
            ),
            resources=(
                (
                    _resource(
                        "Focus Points",
                        "short_rest",
                        amount=1,
                        available=level,
                        pool="Focus Points",
                    ),
                )
                if flurry
                else ()
            ),
            target_access="one or more targets within 5 feet after normal movement, with Martial Arts eligibility (no armor or shield; only Monk weapons wielded)",
            failure_points=tuple(
                point
                for point in (
                    "attacks miss",
                    "no reachable target within 5 feet",
                    "armor, a shield, or a non-Monk weapon disables Martial Arts eligibility",
                    "the Bonus Action is needed for another feature",
                    "no Focus Point remains" if flurry else "",
                )
                if point
            ),
        ),
    )


def _barbarian_javelin(level: int) -> DamageRoutine:
    category: DprCategory = "ranged_sustained"
    attacks = 2 if level >= 5 else 1
    rage_damage = {4: 2, 5: 2, 11: 3, 17: 4}[level]
    rounds = tuple(
        _round(
            number,
            actions=("Attack and throw javelins",),
            action_types=("attack",),
            bonus_actions=("Enter Rage",) if number == 1 else (),
            notes=("Reckless Attack applies to Strength attack rolls; incoming attacks gain Advantage.",),
        )
        for number in range(1, 4)
    )
    events: list[AttackEvent] = []
    for number in range(1, 4):
        if level < 9:
            events.append(
                AttackEvent(
                    name=f"Reckless Rage javelins R{number}",
                    count=attacks,
                    attack_bonus=_pb(level) + _ability_mod(level),
                    advantage="advantage",
                    damage=(_dice(1, 6, "javelin"),),
                    flat_damage=_ability_mod(level) + rage_damage,
                    target_ac=_target_ac(level, category),
                    round_number=number,
                )
            )
        else:
            events.extend(
                (
                    AttackEvent(
                        name=f"Reckless Rage javelin R{number}",
                        count=attacks - 1,
                        attack_bonus=_pb(level) + _ability_mod(level),
                        advantage="advantage",
                        damage=(_dice(1, 6, "javelin"),),
                        flat_damage=_ability_mod(level) + rage_damage,
                        target_ac=_target_ac(level, category),
                        round_number=number,
                    ),
                    AttackEvent(
                        name=f"Brutal Strike javelin R{number}",
                        count=1,
                        attack_bonus=_pb(level) + _ability_mod(level),
                        advantage="normal",
                        damage=(
                            _dice(1, 6, "javelin"),
                            _dice(2 if level >= 17 else 1, 10, "Brutal Strike"),
                        ),
                        flat_damage=_ability_mod(level) + rage_damage,
                        target_ac=_target_ac(level, category),
                        round_number=number,
                    ),
                )
            )
    total_javelins = attacks * 3
    rages = {4: 3, 5: 3, 11: 4, 17: 6}[level]
    return DamageRoutine(
        name=f"Barbarian {level} Reckless Rage Javelin Three-Round Sustained",
        burst_window="sustained",
        recovery="short_rest",
        range_band="ranged 30 ft normal thrown range",
        setup="round 1 bonus action Rage; Reckless Attack declared on each turn",
        events=tuple(event for event in events if event.count > 0),
        category=category,
        level=level,
        resources=("1 Rage", f"{total_javelins} carried javelins before retrieval"),
        notes=(
            "Rage Damage applies because every thrown weapon attack uses Strength.",
            "Brutal Strike is available from level 9; in the sampled level-11 and level-17 rows, one Reckless attack per turn gives up Advantage to apply it on a hit.",
            "The full Rage pool returns on a Long Rest; only one expended Rage returns on each Short Rest.",
        ),
        option_name="Barbarian",
        execution=_execution(
            rounds,
            damage_rounds=3,
            duration="Rage maintained across the three-round window by making attack rolls",
            resources=(
                _resource("Rage", "short_rest", available=rages, timing="setup"),
                _resource(
                    "Thrown javelins",
                    "encounter_low_cost",
                    amount=total_javelins,
                    available=12,
                    kind="other",
                    pool="carried javelins",
                ),
            ),
            preparation_time="carry enough javelins; each is equipped before its attack",
            target_access="one target remains within the javelin's 30-foot normal range for three rounds",
            failure_points=(
                "attacks miss",
                "Reckless Attack grants incoming attackers Advantage",
                "target leaves normal range",
                "javelin inventory is exhausted before retrieval",
            ),
        ),
    )


def _paladin_divine_favor(level: int) -> DamageRoutine:
    category: DprCategory = "ranged_sustained"
    attacks = 2 if level >= 5 else 1
    dexterity = _longbow_gwm_dex_mod(level)
    rounds = tuple(
        _round(
            number,
            actions=("Attack with longbow",),
            action_types=("attack",),
            bonus_actions=("Cast Divine Favor",) if number == 1 else (),
        )
        for number in range(1, 4)
    )
    events = tuple(
        AttackEvent(
            name=f"Divine Favor longbow attacks R{number}",
            count=attacks,
            attack_bonus=_pb(level) + dexterity + 2,
            damage=(_dice(1, 8, "longbow"), _dice(1, 4, "Divine Favor")),
            flat_damage=dexterity + _pb(level),
            target_ac=_target_ac(level, category),
            round_number=number,
        )
        for number in range(1, 4)
    )
    arrows = attacks * 3
    first_slots = {4: 3, 5: 4, 11: 4, 17: 4}[level]
    return DamageRoutine(
        name=f"Paladin {level} Divine Favor Longbow Three-Round Sustained",
        burst_window="sustained",
        recovery="long_rest",
        range_band="ranged 150 ft normal range",
        setup="round 1 bonus action Divine Favor",
        events=events,
        category=category,
        level=level,
        resources=("1 first-level spell slot", f"{arrows} arrows"),
        notes=(
            "Archery Fighting Style and Great Weapon Master are included; GWM adds PB damage to every Attack-action longbow hit.",
            "The build pays Str 13 and uses Dex 17/17/19/20 at levels 4/5/11/17.",
            "This damage-specialized feat/stat branch does not also assume maximum Charisma or support-spell DCs at these levels.",
            "Level 11+ Radiant Strikes is excluded because a longbow is a Ranged weapon, not a Melee weapon.",
        ),
        option_name="Paladin",
        execution=_execution(
            rounds,
            damage_rounds=3,
            duration="Divine Favor lasts 1 minute without Concentration",
            resources=(
                _resource(
                    "1st-level spell slot",
                    "long_rest",
                    available=first_slots,
                    timing="setup",
                    kind="spell_slot",
                    pool="1st-level spell slots",
                ),
                _resource(
                    "Arrows",
                    "encounter_low_cost",
                    amount=arrows,
                    available=20,
                    kind="other",
                    pool="carried arrows",
                ),
            ),
            target_access="one target remains within the longbow's 150-foot normal range",
            failure_points=("weapon attacks miss", "cover or range denies shots", "arrows run out"),
        ),
    )


def _paladin_greatsword_divine_favor(level: int) -> DamageRoutine:
    """Three-round ordinary close route with every feat, slot, setup, and access cost exposed."""

    category: DprCategory = "close_sustained"
    attacks = 2 if level >= 5 else 1
    strength = 4 if level < 8 else 5
    damage = [
        _gwf(2, 6, "greatsword"),
        _gwf(1, 4, "Divine Favor"),
    ]
    if level >= 11:
        damage.append(_gwf(1, 8, "Radiant Strikes"))
    rounds = tuple(
        _round(
            number,
            actions=("Attack with greatsword",),
            action_types=("attack",),
            bonus_actions=("Cast Divine Favor",) if number == 1 else (),
            movement="reach and remain within 5 feet of the target",
        )
        for number in range(1, 4)
    )
    events = tuple(
        AttackEvent(
            name=f"Divine Favor greatsword attacks R{number}",
            count=attacks,
            attack_bonus=_pb(level) + strength,
            damage=tuple(damage),
            flat_damage=strength + _pb(level),
            miss_damage=strength,
            target_ac=_target_ac(level, category),
            round_number=number,
        )
        for number in range(1, 4)
    )
    first_slots = {4: 3, 5: 4, 11: 4, 17: 4}[level]
    return DamageRoutine(
        name=f"Paladin {level} Greatsword GWF GWM Divine Favor Three-Round Sustained",
        burst_window="sustained",
        recovery="long_rest",
        range_band="close 5 ft",
        setup="round 1 bonus action Divine Favor; Great Weapon Master, Great Weapon Fighting, and Graze are build choices",
        events=events,
        category=category,
        level=level,
        resources=(
            "1 first-level spell slot",
            "Great Weapon Master feat",
            "Great Weapon Fighting style",
            "Greatsword Graze mastery",
        ),
        notes=(
            "Great Weapon Master adds PB damage only to the qualifying Attack-action greatsword hits; Graze deals only the Strength modifier on a miss.",
            "The route takes Great Weapon Master at level 4, raises starting Strength 17 to 18, and reaches Strength 20 by level 8; early support-stat optimization is therefore not simultaneous.",
            "Divine Favor lasts 1 minute without Concentration, but its round-1 Bonus Action conflicts with Lay on Hands, every Smite spell, and other Bonus Action options.",
            "Divine Smite and other Smite spells are excluded from this repeatable route rather than silently spending extra slots on successful hits.",
            "Great Weapon Fighting uses the broad benchmark reading for all damage dice rolled for the qualifying attack; applying it only to the weapon dice lowers the route slightly and is table-sensitive.",
        ),
        option_name="Paladin",
        execution=_execution(
            rounds,
            damage_rounds=3,
            duration="Divine Favor lasts up to 1 minute without Concentration",
            resources=(
                _resource(
                    "1st-level spell slot",
                    "long_rest",
                    available=first_slots,
                    timing="setup",
                    kind="spell_slot",
                    pool="1st-level spell slots",
                ),
            ),
            preparation_time="Great Weapon Master selected at level 4; Great Weapon Fighting style and greatsword Graze mastery selected; greatsword acquired",
            target_access="one target remains within 5 feet for three turns",
            failure_points=(
                "weapon attacks miss and only Graze applies",
                "the target leaves 5-foot reach or denies melee access",
                "the Paladin lacks the prepared Divine Favor spell or a 1st-level slot",
                "the encounter ends before the three-round setup is amortized",
            ),
        ),
    )


def _paladin_vex_nick(level: int, *, divine_favor: bool) -> DamageRoutine:
    """Exact three-round Vex/Nick/Dual Wielder route with cross-round state."""

    category: DprCategory = "close_sustained"
    dexterity = 4 if level < 8 else 5
    damage = [_dice(1, 6, "shortsword or scimitar")]
    if divine_favor:
        damage.append(_dice(1, 4, "Divine Favor"))
    if level >= 11:
        damage.append(_dice(1, 8, "Radiant Strikes"))

    if level == 4:
        round_patterns = (
            VexSequenceRound(1, ("vex", "other") if divine_favor else ("vex", "other", "vex")),
            VexSequenceRound(2, ("vex", "other", "vex")),
            VexSequenceRound(3, ("vex", "other", "vex")),
        )
    else:
        round_patterns = (
            VexSequenceRound(
                1,
                ("vex", "other", "vex") if divine_favor else ("vex", "other", "vex", "vex"),
            ),
            VexSequenceRound(
                2,
                sequence_without_vex=("vex", "other", "vex", "vex"),
                sequence_with_vex=("vex", "vex", "other", "vex"),
            ),
            VexSequenceRound(3, ("vex", "vex", "other", "vex")),
        )
    order_note = (
        "At level 4, the Attack action resolves Vex then Nick before the Dual Wielder Bonus Action attack."
        if level == 4
        else "At level 5+, round 2 selects Vex-Vex-Nick-Vex only when Vex survived from round 1; otherwise it selects Vex-Nick-Vex-Vex."
    )

    rounds = tuple(
        _round(
            number,
            actions=("Attack with Vex shortsword and Nick scimitar",),
            action_types=("attack",),
            bonus_actions=(
                ("Cast Divine Favor",)
                if divine_favor and number == 1
                else ("Dual Wielder shortsword attack",)
            ),
            movement="reach and remain within 5 feet of the target",
            notes=(
                "Complete the Attack action in the declared Vex/Nick order, then make the Dual Wielder Bonus Action attack when available.",
                order_note,
            ),
        )
        for number in range(1, 4)
    )
    resources: tuple[ResourceUse, ...] = ()
    resource_labels = (
        "Dual Wielder feat",
        "Two-Weapon Fighting style",
        "Shortsword Vex mastery",
        "Scimitar Nick mastery",
    )
    recovery = "at_will"
    setup = "no prior Vex state; Vex is generated and consumed inside the three-round sequence"
    if divine_favor:
        first_slots = {4: 3, 5: 4, 11: 4, 17: 4}[level]
        resources = (
            _resource(
                "1st-level spell slot: Divine Favor",
                "long_rest",
                available=first_slots,
                timing="setup",
                kind="spell_slot",
                pool="1st-level spell slots",
            ),
        )
        resource_labels = ("1 first-level spell slot", *resource_labels)
        recovery = "long_rest"
        setup = "round 1 bonus action Divine Favor; no prior Vex state"

    route_label = "Divine Favor " if divine_favor else "At-Will "
    return DamageRoutine(
        name=f"Paladin {level} Vex Shortsword Nick Scimitar Dual Wielder {route_label}Three-Round Sustained",
        burst_window="sustained",
        recovery=recovery,
        range_band="close 5 ft",
        setup=setup,
        vex_sequence_events=(
            VexSequenceEvent(
                name="Ordered shortsword Vex and scimitar Nick attacks",
                attack_bonus=_pb(level) + dexterity,
                damage=tuple(damage),
                flat_damage=dexterity,
                target_ac=_target_ac(level, category),
                rounds=round_patterns,
            ),
        ),
        category=category,
        level=level,
        resources=resource_labels,
        notes=(
            "The shortsword and scimitar are both d6 Finesse Light weapons; Two-Weapon Fighting adds Dexterity to the Nick and Dual Wielder extra attacks.",
            "Every attack consumes an existing Vex state whether it hits or misses. Only a landed shortsword Vex attack creates the next state; the scimitar Nick attack never does.",
            "The round-2 order adapts only to the Vex state observable at the start of the turn. It does not assume future hits or grant either extra attack unearned Advantage.",
            "Dual Wielder raises starting Dexterity 17 to 18 at level 4, and the route reaches Dexterity 20 by level 8; that damage branch does not simultaneously maximize Strength or Charisma.",
            "Divine Favor uses the round-1 Bonus Action when present, so the Dual Wielder Bonus Action attack begins in round 2 and no Smite spell is stacked into this route."
            if divine_favor
            else "The at-will route spends the Dual Wielder Bonus Action every round and therefore cannot use Lay on Hands, Divine Favor, or a Smite spell in the same turn.",
        ),
        option_name="Paladin",
        execution=_execution(
            rounds,
            damage_rounds=3,
            combat_setup_rounds=1 if divine_favor else 0,
            duration="Divine Favor lasts up to 1 minute without Concentration" if divine_favor else "three audited turns",
            resources=resources,
            preparation_time="Dual Wielder selected at level 4; Two-Weapon Fighting style plus shortsword Vex and scimitar Nick masteries selected; both weapons acquired",
            target_access="one target remains within 5 feet through all ordered attacks for three turns",
            failure_points=(
                "weapon attacks miss and break the next Vex link",
                "the target leaves 5-foot reach or changes before a Vex benefit can be used",
                "the Paladin needs the Bonus Action for healing, a Smite spell, or another feature",
                "the encounter ends before the three-round sequence is completed",
            ),
        ),
    )


def _paladin_divine_smite_burst(level: int) -> DamageRoutine:
    """Cold-start greatsword turn with Divine Smite paid only after the first hit."""

    category: DprCategory = "close_burst"
    attacks = 2 if level >= 5 else 1
    strength = 4 if level < 8 else 5
    slot_level = {4: 1, 5: 2, 11: 3, 17: 5}[level]
    smite_dice = slot_level + 1
    attack_name = "Greatsword Attack-action hits"
    damage = [_gwf(2, 6, "greatsword")]
    if level >= 11:
        damage.append(_gwf(1, 8, "Radiant Strikes"))

    if level == 4:
        resource_label = "Paladin's Smite free Divine Smite casting (1st level)"
        resource_use = _resource(
            "Conditional Paladin's Smite free casting after first hit",
            "long_rest",
            available=1,
            timing="damage",
            kind="feature",
            pool="Paladin's Smite daily free casting",
        )
    else:
        slot_available = {5: 2, 11: 3, 17: 1}[level]
        resource_label = f"1 {_ordinal(slot_level)}-level spell slot"
        resource_use = _resource(
            f"Conditional {_ordinal(slot_level)}-level Divine Smite slot after first hit",
            "long_rest",
            available=slot_available,
            timing="damage",
            kind="spell_slot",
            pool=f"{_ordinal(slot_level).capitalize()}-level spell slots",
        )

    return DamageRoutine(
        name=f"Paladin {level} Greatsword GWF GWM Divine Smite{slot_level} Cold-Start Burst",
        burst_window="cold_start",
        recovery="long_rest",
        range_band="close 5 ft",
        setup="no prebuff; cast Divine Smite as a bonus action immediately after the first landed greatsword hit",
        events=(
            AttackEvent(
                name=attack_name,
                count=attacks,
                attack_bonus=_pb(level) + strength,
                damage=tuple(damage),
                flat_damage=strength + _pb(level),
                miss_damage=strength,
                target_ac=_target_ac(level, category),
            ),
        ),
        first_hit_rider_events=(
            FirstHitRiderEvent(
                name=f"Divine Smite {slot_level} first-hit rider",
                trigger_event_names=(attack_name,),
                damage=(_gwf(smite_dice, 8, f"Divine Smite {slot_level}"),),
            ),
        ),
        category=category,
        level=level,
        resources=(
            resource_label,
            "Great Weapon Master feat",
            "Great Weapon Fighting style",
            "Greatsword Graze mastery",
        ),
        notes=(
            "Divine Smite is declared only after the first hit. If every greatsword attack misses, Graze still applies but the Bonus Action and free casting or spell slot are not spent.",
            "Great Weapon Master adds PB damage to the qualifying Attack-action hits, while Graze deals only Strength on a miss.",
            "No Divine Favor is active: it would compete for the same Bonus Action on this cold-start turn.",
            "Great Weapon Fighting uses the benchmark's broad reading for the greatsword, Radiant Strikes, and Divine Smite dice; weapon-dice-only tables produce a lower result.",
            "The route uses the level's highest Paladin slot requested for this burst comparison; it is a limited peak, not a repeatable default turn.",
        ),
        option_name="Paladin",
        execution=_execution(
            (
                _round(
                    1,
                    actions=("Attack with greatsword",),
                    action_types=("attack",),
                    bonus_actions=("Cast Divine Smite immediately after the first hit",),
                    movement="reach and remain within 5 feet of the target",
                    notes=("All misses leave the conditional Divine Smite resource unspent.",),
                ),
            ),
            damage_rounds=1,
            duration="one cold-start turn",
            resources=(resource_use,),
            preparation_time="Great Weapon Master selected at level 4; Great Weapon Fighting style and greatsword Graze mastery selected; greatsword acquired",
            target_access="one target is within 5 feet for every greatsword attack",
            failure_points=(
                "all weapon attacks miss, leaving only Graze and no Divine Smite cast",
                "the target denies 5-foot melee access",
                "the Paladin needs the Bonus Action for another feature",
                "the requested spell slot or daily free casting is unavailable",
            ),
        ),
    )


def _ranger_hunters_mark(level: int) -> DamageRoutine:
    category: DprCategory = "ranged_sustained"
    attacks = 2 if level >= 5 else 1
    dexterity = _longbow_gwm_dex_mod(level)
    advantage = "advantage" if level >= 17 else "normal"
    rounds = tuple(
        _round(
            number,
            actions=("Attack with longbow",),
            action_types=("attack",),
            bonus_actions=("Cast Hunter's Mark with Favored Enemy",) if number == 1 else (),
        )
        for number in range(1, 4)
    )
    events = tuple(
        AttackEvent(
            name=f"Hunter's Mark longbow attacks R{number}",
            count=attacks,
            attack_bonus=_pb(level) + dexterity + 2,
            advantage=advantage,
            damage=(_dice(1, 8, "longbow"), _dice(1, 6, "Hunter's Mark")),
            flat_damage=dexterity + _pb(level),
            target_ac=_target_ac(level, category),
            round_number=number,
        )
        for number in range(1, 4)
    )
    arrows = attacks * 3
    free_casts = {4: 2, 5: 3, 11: 4, 17: 6}[level]
    concentration_failure = (
        "incapacitation or starting another Concentration effect ends Hunter's Mark"
        if level >= 13
        else "Concentration on Hunter's Mark is broken"
    )
    return DamageRoutine(
        name=f"Ranger {level} Hunter's Mark Longbow Three-Round Sustained",
        burst_window="sustained",
        recovery="long_rest",
        range_band="ranged 90-foot setup, 150-foot normal weapon range",
        setup="round 1 bonus action Hunter's Mark using Favored Enemy",
        events=events,
        category=category,
        level=level,
        resources=("1 Favored Enemy free cast", f"{arrows} arrows"),
        notes=(
            "Archery Fighting Style and Great Weapon Master are included; GWM adds PB damage to every Attack-action longbow hit.",
            "The build pays Str 13 and uses Dex 17/17/19/20 at levels 4/5/11/17.",
            "This damage-specialized feat/stat branch does not also assume maximum Wisdom or support-spell DCs at these levels.",
            "Precise Hunter supplies Advantage at level 17; no subclass damage is assumed.",
        ),
        option_name="Ranger",
        execution=_execution(
            rounds,
            damage_rounds=3,
            duration="Hunter's Mark lasts up to 1 hour",
            concentration=True,
            resources=(
                _resource(
                    "Favored Enemy Hunter's Mark cast",
                    "long_rest",
                    available=free_casts,
                    timing="setup",
                    pool="Favored Enemy free casts",
                ),
                _resource(
                    "Arrows",
                    "encounter_low_cost",
                    amount=arrows,
                    available=20,
                    kind="other",
                    pool="carried arrows",
                ),
            ),
            target_access="the marked target starts within 90 feet and remains within longbow normal range",
            failure_points=(
                concentration_failure,
                "marked target falls and moving the mark costs a later bonus action",
                "weapon attacks miss",
                "cover or range denies shots",
            ),
        ),
    )


def _ranger_vex_nick_hunters_mark(level: int) -> DamageRoutine:
    """Cold-start Hunter's Mark with exact Light/Nick/Dual Wielder sequencing."""

    category: DprCategory = "close_sustained"
    dexterity = 4 if level < 8 else 5
    free_casts = {4: 2, 5: 3, 11: 4, 17: 6}[level]
    concentration_failure = (
        "incapacitation or starting another Concentration effect ends Hunter's Mark"
        if level >= 13
        else "damage or another interruption breaks Concentration on Hunter's Mark"
    )

    if level == 4:
        round_patterns = (
            VexSequenceRound(1, ("vex", "other")),
            VexSequenceRound(2, ("vex", "other", "vex")),
            VexSequenceRound(3, ("vex", "other", "vex")),
        )
        order_notes = (
            "R1 order: Vex shortsword > Nick scimitar; Hunter's Mark occupies the Bonus Action.",
            "R2 order: Vex shortsword > Nick scimitar > Dual Wielder shortsword.",
            "R3 order: Vex shortsword > Nick scimitar > Dual Wielder shortsword.",
        )
    elif level < 17:
        round_patterns = (
            VexSequenceRound(1, ("vex", "other", "vex")),
            VexSequenceRound(
                2,
                sequence_without_vex=("vex", "other", "vex", "vex"),
                sequence_with_vex=("vex", "vex", "other", "vex"),
            ),
            VexSequenceRound(3, ("vex", "vex", "other", "vex")),
        )
        order_notes = (
            "R1 order: Vex shortsword > Nick scimitar > Vex shortsword; Hunter's Mark occupies the Bonus Action.",
            "R2 uses Vex > Nick > Vex > Vex without a carried Vex state, or Vex > Vex > Nick > Vex when that state survived R1.",
            "R3 order: Vex shortsword > Vex shortsword > Nick scimitar > Dual Wielder shortsword.",
        )
    else:
        # Precise Hunter grants Advantage on every attack against the marked
        # creature, so Vex is redundant at level 17. Ordinary AttackEvents keep
        # that independent source of Advantage explicit rather than pretending
        # every scimitar or missed shortsword also creates a Vex state.
        round_patterns = ()
        order_notes = (
            "R1 order: Vex shortsword > Nick scimitar > Vex shortsword; Hunter's Mark occupies the Bonus Action.",
            "R2 order: Vex shortsword > Vex shortsword > Nick scimitar > Dual Wielder shortsword.",
            "R3 order: Vex shortsword > Vex shortsword > Nick scimitar > Dual Wielder shortsword.",
        )

    rounds = tuple(
        _round(
            number,
            actions=("Attack with Vex shortsword and Nick scimitar",),
            action_types=("attack",),
            bonus_actions=(
                ("Cast Hunter's Mark with Favored Enemy",)
                if number == 1
                else ("Dual Wielder shortsword attack",)
            ),
            movement="reach and remain within 5 feet of the marked target",
            notes=(
                "The Nick Light-property attack is part of the Attack action; the Dual Wielder attack remains a Bonus Action.",
                order_notes[number - 1],
            ),
        )
        for number in range(1, 4)
    )

    common_event = {
        "attack_bonus": _pb(level) + dexterity,
        "damage": (_dice(1, 6, "shortsword or scimitar"), _dice(1, 6, "Hunter's Mark")),
        "flat_damage": dexterity,
        "target_ac": _target_ac(level, category),
    }
    vex_sequences: tuple[VexSequenceEvent, ...] = ()
    attacks: tuple[AttackEvent, ...] = ()
    if level < 17:
        vex_sequences = (
            VexSequenceEvent(
                name="Ordered Hunter's Mark shortsword Vex and scimitar Nick attacks",
                rounds=round_patterns,
                **common_event,
            ),
        )
    else:
        attacks = tuple(
            AttackEvent(
                name=f"Precise Hunter marked dual-wield attacks R{number}",
                count=3 if number == 1 else 4,
                advantage="advantage",
                round_number=number,
                **common_event,
            )
            for number in range(1, 4)
        )

    return DamageRoutine(
        name=f"Ranger {level} Vex Shortsword Nick Scimitar Dual Wielder Hunter's Mark Three-Round Sustained",
        burst_window="sustained",
        recovery="long_rest",
        range_band="close 5 ft",
        setup="round 1 bonus action Hunter's Mark using Favored Enemy; no prior Vex state",
        events=attacks,
        vex_sequence_events=vex_sequences,
        category=category,
        level=level,
        resources=(
            "1 Favored Enemy free cast",
            "Dual Wielder feat",
            "Two-Weapon Fighting style",
            "Shortsword Vex mastery",
            "Scimitar Nick mastery",
        ),
        notes=(
            "The shortsword and scimitar are d6 Finesse Light weapons. Two-Weapon Fighting adds Dexterity to the Nick and Dual Wielder extra attacks.",
            "Hunter's Mark adds 1d6 Force damage to every hit, uses Concentration, and costs the round-1 Bonus Action; moving it to a new target costs another Bonus Action and removes that turn's Dual Wielder attack.",
            "Every attack consumes an existing Vex state whether it hits or misses. Only a landed shortsword Vex attack creates the next state; a scimitar Nick attack never does.",
            "At level 17, Precise Hunter grants Advantage against the marked target independently, so Vex adds no further hit benefit and the routine uses explicit advantaged attacks instead of manufacturing Vex state.",
            "Dual Wielder raises starting Dexterity 17 to 18 at level 4, and the route reaches Dexterity 20 by level 8; it does not simultaneously maximize Wisdom or take a different level-4 feat.",
            "The route commits both Ranger Weapon Mastery choices, the level-2 Fighting Style, the level-4 feat, Concentration, and the later-turn Bonus Action to one-target melee pressure.",
        ),
        option_name="Ranger",
        execution=_execution(
            rounds,
            damage_rounds=3,
            combat_setup_rounds=1,
            preparation_time="Hunter's Mark is always prepared through Favored Enemy; Two-Weapon Fighting selected at level 2; Dual Wielder selected at level 4; shortsword Vex and scimitar Nick masteries selected after a Long Rest; both weapons acquired",
            duration="Hunter's Mark lasts up to 1 hour; three consecutive attack turns modeled",
            concentration=True,
            resources=(
                _resource(
                    "Favored Enemy Hunter's Mark cast",
                    "long_rest",
                    available=free_casts,
                    timing="setup",
                    pool="Favored Enemy free casts",
                ),
            ),
            target_access="one visible creature is within Hunter's Mark's 90-foot range on round 1 and remains within 5 feet for every attack through round 3",
            failure_points=(
                concentration_failure,
                "the marked target drops to 0 HP or leaves 5-foot reach, forcing lost attacks or a later Bonus Action to move the mark",
                "weapon attacks miss and break the next Vex link",
                "the Ranger needs the Bonus Action for Nature's Veil, moving Hunter's Mark, or another feature",
                "the encounter ends before the three-round setup is amortized",
            ),
        ),
    )


def _sorcerer_innate_fire_bolt(level: int) -> DamageRoutine:
    category: DprCategory = "ranged_sustained"
    events = tuple(
        AttackEvent(
            name=f"Innate Sorcery Fire Bolt R{number}",
            count=1,
            attack_bonus=_pb(level) + _ability_mod(level),
            advantage="advantage",
            damage=(_dice(_cantrip_dice(level), 10, "Fire Bolt"),),
            target_ac=_target_ac(level, category),
            round_number=number,
        )
        for number in range(1, 4)
    )
    rounds = tuple(
        _round(
            number,
            actions=("Cast Fire Bolt",),
            action_types=("magic",),
            bonus_actions=("Activate Innate Sorcery",) if number == 1 else (),
        )
        for number in range(1, 4)
    )
    return DamageRoutine(
        name=f"Sorcerer {level} Innate Sorcery Fire Bolt Three-Round Sustained",
        burst_window="sustained",
        recovery="long_rest",
        range_band="ranged 120 ft",
        setup="round 1 bonus action Innate Sorcery",
        events=events,
        category=category,
        level=level,
        resources=("1 Innate Sorcery use",),
        notes=(
            "Innate Sorcery grants Advantage to each Sorcerer spell attack for 1 minute.",
            "Fire Bolt must be selected as one of the Sorcerer's cantrips; it is not a daily preparation.",
            "No Metamagic option or Sorcery Point is used in this baseline.",
            *(
                ("The ledger pays one of the two direct Innate Sorcery uses; the level-7 Sorcery Incarnate 2-SP fallback is not charged or used.",)
                if level >= 7
                else ()
            ),
            *(
                (f"Sorcerous Restoration can restore up to {level // 2} spent Sorcery Points after one Short Rest per Long Rest, but it cannot restore this direct Innate Sorcery use.",)
                if level >= 5
                else ()
            ),
        ),
        option_name="Sorcerer",
        execution=_execution(
            rounds,
            damage_rounds=3,
            preparation_time="Fire Bolt selected as one of the Sorcerer's cantrips; no precombat action",
            duration="Innate Sorcery lasts 1 minute without Concentration",
            resources=(
                _resource("Innate Sorcery", "long_rest", available=2, timing="setup"),
            ),
            target_access="one visible target within 120 feet each round",
            failure_points=("spell attacks miss despite Advantage", "cover or range prevents the attacks"),
        ),
    )


def _warlock_pact_slot_level(level: int) -> int:
    if level >= 9:
        return 5
    if level >= 7:
        return 4
    if level >= 5:
        return 3
    if level >= 3:
        return 2
    return 1


def _warlock_pact_slots(level: int) -> int:
    if level >= 17:
        return 4
    if level >= 11:
        return 3
    return 2 if level >= 2 else 1


def _warlock_invocations(level: int) -> int:
    return {4: 3, 5: 5, 11: 7, 12: 8, 17: 9}[level]


def _warlock_gwm_charisma(level: int) -> int:
    """GWM route: CHA 17, GWM at 4, +2 CHA at 8, then CHA 20 at 12."""

    if level < 8:
        return 3
    if level < 12:
        return 4
    return 5


def _warlock_blade_attacks(level: int) -> int:
    if level >= 12:
        return 3
    if level >= 5:
        return 2
    return 1


def _warlock_agonizing_eldritch_blast(level: int) -> DamageRoutine:
    """At-will ranged comparator that does not hide Hex's slot and Concentration."""

    category: DprCategory = "ranged_sustained"
    beams = _cantrip_dice(level)
    events = tuple(
        AttackEvent(
            name=f"Agonizing Eldritch Blast R{number}",
            count=beams,
            attack_bonus=_pb(level) + _ability_mod(level),
            damage=(_dice(1, 10, "Eldritch Blast"),),
            flat_damage=_ability_mod(level),
            target_ac=_target_ac(level, category),
            round_number=number,
        )
        for number in range(1, 4)
    )
    rounds = tuple(
        _round(
            number,
            actions=("Cast Eldritch Blast",),
            action_types=("magic",),
        )
        for number in range(1, 4)
    )
    return DamageRoutine(
        name=f"Warlock {level} Agonizing Eldritch Blast Three-Round At-Will",
        burst_window="sustained",
        recovery="at_will",
        range_band="ranged 120 ft",
        setup="none",
        events=events,
        category=category,
        level=level,
        resources=("Agonizing Blast invocation: Eldritch Blast",),
        notes=(
            "Agonizing Blast adds Charisma to every beam's damage roll.",
            "No Hex, Pact Magic slot, Concentration, Repelling Blast, magic item, or subclass rider is assumed.",
            "Selecting Agonizing Blast for a different cantrip is a separate repeatable invocation choice.",
        ),
        option_name="Warlock",
        execution=_execution(
            rounds,
            damage_rounds=3,
            preparation_time="Eldritch Blast selected as a Warlock cantrip and Agonizing Blast selected for it; no precombat action",
            duration="each Eldritch Blast is instantaneous",
            target_access="one target remains within 120 feet with clear lines of effect for every beam",
            failure_points=("one or more beams miss", "cover or range prevents the attacks"),
        ),
    )


def _warlock_agonizing_true_strike(level: int) -> DamageRoutine:
    """At-will Pact Blade comparator using the direct 2024 True Strike reading."""

    category: DprCategory = "close_sustained"
    radiant_dice = _cantrip_dice(level) - 1
    damage = [_dice(1, 10, "two-handed versatile pact longsword")]
    if radiant_dice:
        damage.append(_dice(radiant_dice, 6, "True Strike radiant"))
    events = tuple(
        AttackEvent(
            name=f"Agonizing True Strike pact longsword attack R{number}",
            count=1,
            attack_bonus=_pb(level) + _ability_mod(level),
            damage=tuple(damage),
            flat_damage=2 * _ability_mod(level),
            target_ac=_target_ac(level, category),
            round_number=number,
        )
        for number in range(1, 4)
    )
    lifedrinker = tuple(
        FirstHitRiderEvent(
            name=f"Lifedrinker R{number}",
            trigger_event_names=(f"Agonizing True Strike pact longsword attack R{number}",),
            damage=(_dice(1, 6, "Lifedrinker"),),
            round_number=number,
        )
        for number in range(1, 4)
    ) if level >= 9 else ()
    rounds = tuple(
        _round(
            number,
            actions=("Cast True Strike and make its pact-longsword attack",),
            action_types=("magic",),
            movement="reach and remain within 5 feet of the target",
        )
        for number in range(1, 4)
    )
    invocations_used = 3 if level >= 9 else 2
    return DamageRoutine(
        name=f"Warlock {level} Agonizing True Strike Pact Longsword Three-Round Melee",
        burst_window="sustained",
        recovery="at_will",
        range_band="close 5 ft",
        setup="none after the persistent pact bond and character-build choices",
        events=events,
        first_hit_rider_events=lifedrinker,
        category=category,
        level=level,
        resources=(
            "Pact of the Blade invocation",
            "Agonizing Blast invocation: True Strike",
            *(("Lifedrinker invocation",) if level >= 9 else ()),
        ),
        notes=(
            "True Strike uses Charisma for the embedded weapon attack's attack and damage rolls; Agonizing Blast adds Charisma once more to that cantrip's damage roll.",
            "That Agonizing-Blast interaction is the project's direct text reading, but tables dispute whether the embedded weapon's damage roll counts as the cantrip's damage roll. If a table says it does not, subtract one Charisma modifier per hit and treat this as a rules-sensitivity comparator rather than rank-driving evidence.",
            "Agonizing Blast is added once to the attack's combined damage roll, not once to the weapon dice and again to True Strike's Radiant dice.",
            "The non-Heavy versatile longsword is used two-handed for 1d10, so this route needs neither Strength 13 nor Great Weapon Master.",
            "True Strike takes the Magic action. Thirsting Blade, Devouring Blade, and Great Weapon Master's Heavy Weapon Mastery therefore do not add attacks or PB damage.",
            "Lifedrinker still applies once per turn at Warlock 9+ because it requires only a pact-weapon hit, not the Attack action.",
            "Agonizing Blast is repeatable, but selecting it for both True Strike and Eldritch Blast would cost another invocation; this route does not assume both.",
            f"The route uses {invocations_used} of the {_warlock_invocations(level)} available invocations at this level.",
            "No Eldritch Smite, spell slot, Concentration effect, Weapon Master feat, mastery property, or subclass rider is included.",
            "The conjured pact longsword is treated as the chosen standard longsword for True Strike's weapon-worth component. A table that assigns the conjured weapon no value needs an eligible magic weapon to bond instead, making the route item-dependent.",
            "The pact weapon is already ready. If it must be conjured or rebound in combat, Pact of the Blade consumes that turn's Bonus Action even though True Strike itself uses the Magic action.",
        ),
        option_name="Warlock",
        execution=_execution(
            rounds,
            damage_rounds=3,
            preparation_time="True Strike selected as a Warlock cantrip; Pact of the Blade and Agonizing Blast (True Strike) selected; pact longsword bonded and in hand before initiative",
            duration="each True Strike is instantaneous; the pact bond persists until its listed ending condition",
            target_access="one target remains within 5 feet for every spell-granted pact-longsword attack",
            failure_points=(
                "the spell-granted weapon attack misses",
                "the target denies or leaves 5-foot melee access",
                "the pact bond has ended or the weapon is unavailable",
                "the Warlock cannot safely remain in contact with only light-armor base proficiency",
            ),
        ),
    )


def _warlock_gwm_pact_blade(level: int, rider: str = "none") -> DamageRoutine:
    """Three-round Attack-action Blade route with feat/stat/invocation costs exposed."""

    if rider not in {"none", "hex", "spirit_shroud"}:
        raise ValueError(f"unsupported Warlock pact-blade rider {rider!r}")
    if rider == "spirit_shroud" and level < 5:
        raise ValueError("Spirit Shroud requires a level-3 Pact Magic slot")

    category: DprCategory = "close_sustained"
    attacks = _warlock_blade_attacks(level)
    charisma = _warlock_gwm_charisma(level)
    pact_level = _warlock_pact_slot_level(level)
    pact_slots = _warlock_pact_slots(level)
    per_hit_damage = [_dice(2, 6, "greatsword")]
    if rider == "hex":
        per_hit_damage.append(_dice(1, 6, "Hex"))
    elif rider == "spirit_shroud":
        per_hit_damage.append(
            _dice(1 + int(pact_level >= 5), 8, "Spirit Shroud")
        )

    label = {
        "none": "At-Will",
        "hex": "Hex Cold Start",
        "spirit_shroud": "Spirit Shroud Cold Start",
    }[rider]
    events = tuple(
        AttackEvent(
            name=f"{label} pact-greatsword Attack-action attacks R{number}",
            count=attacks,
            attack_bonus=_pb(level) + charisma,
            damage=tuple(per_hit_damage),
            flat_damage=charisma + _pb(level),
            target_ac=_target_ac(level, category),
            round_number=number,
        )
        for number in range(1, 4)
    )
    lifedrinker = tuple(
        FirstHitRiderEvent(
            name=f"Lifedrinker R{number}",
            trigger_event_names=(f"{label} pact-greatsword Attack-action attacks R{number}",),
            damage=(_dice(1, 6, "Lifedrinker"),),
            round_number=number,
        )
        for number in range(1, 4)
    ) if level >= 9 else ()

    setup_bonus_action = {
        "none": (),
        "hex": ("Cast Hex",),
        "spirit_shroud": (f"Cast Spirit Shroud with a level-{pact_level} Pact Magic slot",),
    }[rider]
    rounds = tuple(
        _round(
            number,
            actions=("Use the Attack action with the pact greatsword",),
            action_types=("attack",),
            bonus_actions=setup_bonus_action if number == 1 else (),
            movement="reach and remain within 5 feet of the target",
        )
        for number in range(1, 4)
    )

    resource_uses: tuple[ResourceUse, ...] = ()
    resource_labels: list[str] = []
    if rider != "none":
        spell_name = "Hex" if rider == "hex" else "Spirit Shroud"
        resource_uses = (
            _resource(
                f"Level-{pact_level} Pact Magic slot: {spell_name}",
                "short_rest",
                available=pact_slots,
                timing="setup",
                kind="spell_slot",
                pool="Pact Magic slots",
            ),
        )
        resource_labels.extend((f"1 level-{pact_level} Pact Magic slot", "Concentration for three rounds"))

    blade_invocations = 1 + int(level >= 5) + int(level >= 9) + int(level >= 12)
    duration = {
        "none": "the pact bond persists until its listed ending condition",
        "hex": f"Hex lasts up to {('4 hours' if pact_level == 2 else '8 hours' if pact_level in (3, 4) else '24 hours')} from the level-{pact_level} Pact Magic slot",
        "spirit_shroud": "Spirit Shroud lasts up to 1 minute with Concentration",
    }[rider]
    return DamageRoutine(
        name=f"Warlock {level} Pact Blade GWM Greatsword {label} Three-Round",
        burst_window="sustained" if rider == "none" else "cold_start",
        recovery="at_will" if rider == "none" else "short_rest",
        range_band="close 5 ft",
        setup=(
            "none after persistent pact bond and character-build choices"
            if rider == "none"
            else f"round 1 bonus action casts {'Hex' if rider == 'hex' else 'Spirit Shroud'}"
        ),
        events=events,
        first_hit_rider_events=lifedrinker,
        category=category,
        level=level,
        resources=tuple(
            (
                "Great Weapon Master feat and Strength 13+",
                f"{blade_invocations} Blade-package invocations",
                *resource_labels,
            )
        ),
        notes=(
            "Great Weapon Master adds PB damage to each qualifying Attack-action Heavy-weapon hit; its unreliable critical/kill Bonus Action attack is not credited.",
            "The pact greatsword has no usable mastery property unless the Warlock separately spends the Weapon Master feat; no Graze or other mastery is modeled.",
            "The Heavy property and Great Weapon Master both require Strength 13. The route starts CHA 17/Str 13, takes GWM at level 4 (raising Strength), reaches CHA 19 at level 8, and reaches CHA 20 at level 12.",
            "Thirsting Blade gives two attacks at Warlock 5; Devouring Blade gives the third only at Warlock 12, never at 11.",
            *(
                ("Lifedrinker contributes 1d6 only on the first successful pact-weapon hit each turn; its optional Hit Die healing is not damage and is not spent.",)
                if level >= 9
                else ()
            ),
            f"The Blade package uses {blade_invocations} of the {_warlock_invocations(level)} available invocations before defense, utility, Agonizing Blast, or Eldritch Smite.",
            *(
                ("Hex must already occupy one of the Warlock's level-up-locked prepared-spell choices. It uses the round-1 Bonus Action, one Pact Magic slot, and Concentration; moving it after the target drops costs a later Bonus Action.",)
                if rider == "hex"
                else ()
            ),
            *(
                (f"Spirit Shroud is a TCE additional Warlock spell and must already occupy a level-up-locked prepared-spell choice. It adds {1 + int(pact_level >= 5)}d8 only against a creature within 10 feet, but the greatsword route still requires 5-foot reach; it uses the round-1 Bonus Action, one top-level Pact slot, and Concentration.",)
                if rider == "spirit_shroud"
                else ()
            ),
            *(("Hex and Spirit Shroud are mutually exclusive Concentration plans and are never stacked in this routine.",) if rider != "none" else ()),
            "The pact greatsword is already bonded/conjured and in hand. If it is not ready, Pact of the Blade needs the round-1 Bonus Action and conflicts with Hex or Spirit Shroud setup.",
            "Eldritch Smite is excluded from this repeatable line rather than being treated as sustained damage.",
            "The base Warlock has light armor, no shield training, and no built-in concentration protection; contact and build-defense costs remain outside the raw DPR number.",
        ),
        option_name="Warlock",
        execution=_execution(
            rounds,
            damage_rounds=3,
            preparation_time="Pact of the Blade and the level-appropriate Blade invocations selected; GWM and Strength 13+ paid; pact greatsword bonded and in hand before initiative",
            duration=duration,
            concentration=rider != "none",
            resources=resource_uses,
            target_access=(
                "the Hex target starts visible within 90 feet and remains within 5 feet for every attack"
                if rider == "hex"
                else "one target remains within 5 feet for every attack"
            ),
            failure_points=tuple(
                (
                    "one or more pact-weapon attacks miss",
                    "the target denies or leaves 5-foot melee access",
                    "the pact bond has ended or the weapon is unavailable",
                    "the Warlock cannot safely maintain contact in light armor",
                    *(("Concentration is broken",) if rider != "none" else ()),
                    *(("the Hex target falls and moving Hex costs a later Bonus Action",) if rider == "hex" else ()),
                    *(("the top-level Pact Magic slot is unavailable or needed for control/defense",) if rider == "spirit_shroud" else ()),
                )
            ),
        ),
    )


def _warlock_spirit_shroud_eldritch_smite_dump(level: int) -> DamageRoutine:
    """Cold-start slot dump; Smite's first-hit Prone affects only later attacks."""

    if level < 5:
        raise ValueError("Eldritch Smite and Spirit Shroud require Warlock level 5+")
    category: DprCategory = "close_burst"
    attacks = _warlock_blade_attacks(level)
    charisma = _warlock_gwm_charisma(level)
    pact_level = _warlock_pact_slot_level(level)
    pact_slots = _warlock_pact_slots(level)
    smite_rounds = min(3, pact_slots - 1)
    spirit_dice = 1 + int(pact_level >= 5)
    base_damage = (
        _dice(2, 6, "greatsword"),
        _dice(spirit_dice, 8, "Spirit Shroud"),
    )
    smite_damage = [_dice(1 + pact_level, 8, "Eldritch Smite")]
    if level >= 9:
        smite_damage.append(_dice(1, 6, "Lifedrinker"))

    sequence_events = tuple(
        FirstHitAdvantageSequenceEvent(
            name=f"Eldritch Smite first-hit Prone pact-greatsword sequence R{number}",
            count=attacks,
            attack_bonus=_pb(level) + charisma,
            damage=base_damage,
            flat_damage=charisma + _pb(level),
            target_ac=_target_ac(level, category),
            first_hit_rider_name=(
                "Eldritch Smite plus Lifedrinker; no-save Prone grants Advantage only to later same-turn 5-foot attacks"
                if level >= 9
                else "Eldritch Smite; no-save Prone grants Advantage only to later same-turn 5-foot attacks"
            ),
            first_hit_rider_damage=tuple(smite_damage),
            round_number=number,
        )
        for number in range(1, smite_rounds + 1)
    )
    ordinary_events = tuple(
        AttackEvent(
            name=f"Spirit Shroud pact-greatsword Attack-action attacks R{number}",
            count=attacks,
            attack_bonus=_pb(level) + charisma,
            damage=base_damage,
            flat_damage=charisma + _pb(level),
            target_ac=_target_ac(level, category),
            round_number=number,
        )
        for number in range(smite_rounds + 1, 4)
    )
    ordinary_lifedrinker = tuple(
        FirstHitRiderEvent(
            name=f"Lifedrinker R{number}",
            trigger_event_names=(f"Spirit Shroud pact-greatsword Attack-action attacks R{number}",),
            damage=(_dice(1, 6, "Lifedrinker"),),
            round_number=number,
        )
        for number in range(smite_rounds + 1, 4)
    ) if level >= 9 else ()
    rounds = tuple(
        _round(
            number,
            actions=("Use the Attack action with the pact greatsword",),
            action_types=("attack",),
            bonus_actions=(f"Cast Spirit Shroud with a level-{pact_level} Pact Magic slot",) if number == 1 else (),
            movement="reach and remain within 5 feet of an eligible target",
            notes=(
                "Expend one Pact Magic slot through Eldritch Smite on the first successful hit; if the target is Huge or smaller and not immune, Prone grants Advantage only to later same-turn attacks."
                if number <= smite_rounds
                else "No Eldritch Smite slot remains for this round.",
            ),
        )
        for number in range(1, 4)
    )
    blade_invocations = 1 + int(level >= 5) + int(level >= 9) + int(level >= 12)
    smite_resources = tuple(
        _resource(
            "Pact Magic slot expended through Eldritch Smite",
            "short_rest",
            available=pact_slots,
            timing="damage",
            kind="feature",
            round_number=number,
            pool="Pact Magic slots",
        )
        for number in range(1, smite_rounds + 1)
    )
    cunning_restored = (pact_slots + 1) // 2
    return DamageRoutine(
        name=f"Warlock {level} Pact Blade GWM Spirit Shroud plus Eldritch Smite Slot-Dump Three-Round Cold Start",
        burst_window="cold_start",
        recovery="short_rest",
        range_band="close 5 ft",
        setup="round 1 bonus action casts Spirit Shroud; first successful hit in each funded round spends one Eldritch Smite slot",
        events=ordinary_events,
        first_hit_rider_events=ordinary_lifedrinker,
        first_hit_advantage_events=sequence_events,
        category=category,
        level=level,
        resources=(
            f"all {pact_slots} level-{pact_level} Pact Magic slots",
            "Concentration for three rounds",
            "Great Weapon Master feat and Strength 13+",
            f"{blade_invocations + 1} invocations including Eldritch Smite",
        ),
        notes=(
            f"Round 1 casts Spirit Shroud with one Pact slot; {smite_rounds} remaining slot{'s are' if smite_rounds != 1 else ' is'} spent through Eldritch Smite once per turn, never once per attack.",
            "Spirit Shroud is a TCE additional Warlock spell that must already occupy a level-up-locked prepared-spell choice; it uses Concentration and cannot be stacked with Hex.",
            "Eldritch Smite is a hit-triggered invocation feature, not another spell cast. Spending its slot on the Spirit Shroud turn does not violate the one-slot-to-cast-spells-per-turn rule.",
            "The first successful hit in a funded round deals Eldritch Smite damage and can impose Prone without a save on a Huge-or-smaller target. The triggering attack is normal; only later attacks within 5 feet gain Advantage.",
            "If the first attack misses, the next attack remains normal. Once Prone is applied, later same-turn Advantage persists through a miss; no Prone state or Advantage is carried into the next modeled turn.",
            "Targets larger than Huge, immune to Prone, or attacked from beyond 5 feet still take Smite damage but do not enable the modeled later-attack Advantage.",
            "Great Weapon Master adds PB only to the Attack-action greatsword hits. No GWM Hew Bonus Action, Weapon Master feat, Graze, external prone setup, subclass feature, or magic item is credited.",
            "Thirsting Blade supplies two attacks from level 5. Devouring Blade supplies three only from level 12; the level-11 row remains at two attacks.",
            *(
                ("Lifedrinker is folded into the same first successful hit as Eldritch Smite in funded rounds and appears separately once on the first hit in any unfunded round.",)
                if level >= 9
                else ()
            ),
            f"The route uses {blade_invocations + 1} of {_warlock_invocations(level)} invocations and clears the entire short-rest Pact slot pool, leaving none for Counterspell, defense, control, or another encounter before recovery.",
            f"Magical Cunning can restore at most {cunning_restored} slot{'s' if cunning_restored != 1 else ''} after a 1-minute rite once per Long Rest at this level; it is not an in-combat refund and is not included in the three-round damage.",
            "The base Warlock remains a light-armored, no-shield, no-mastery chassis whose Concentration and contact risks are not expressed by the raw expected DPR.",
            "The pact greatsword is already ready. If it must be conjured or rebound in combat, Pact of the Blade consumes the same round-1 Bonus Action as Spirit Shroud.",
        ),
        option_name="Warlock",
        execution=_execution(
            rounds,
            damage_rounds=3,
            preparation_time="Pact of the Blade, Thirsting Blade, level-appropriate Blade chain, and Eldritch Smite selected; GWM and Strength 13+ paid; pact greatsword bonded and in hand before initiative",
            duration="Spirit Shroud lasts up to 1 minute with Concentration; Eldritch Smite and its Prone application are instantaneous on each funded hit",
            concentration=True,
            resources=(
                _resource(
                    f"Level-{pact_level} Pact Magic slot: Spirit Shroud",
                    "short_rest",
                    available=pact_slots,
                    timing="setup",
                    kind="spell_slot",
                    pool="Pact Magic slots",
                ),
                *smite_resources,
            ),
            target_access="one Huge-or-smaller, non-Prone-immune target remains within 5 feet for all attacks; this stricter access enables the no-save Prone Advantage branch",
            failure_points=(
                "the first or later pact-weapon attacks miss",
                "the target is larger than Huge or immune to Prone, removing later-attack Advantage",
                "the target is not within 5 feet when later attacks are made, so Prone would impose Disadvantage rather than Advantage",
                "the target denies or leaves melee access",
                "Concentration on Spirit Shroud is broken",
                "the full Pact Magic slot pool is unavailable or needed for stronger control, defense, or a later encounter",
                "the pact bond has ended or the weapon is unavailable",
                "the Warlock cannot safely maintain contact in light armor",
            ),
        ),
    )


def _warlock_hex_eldritch_smite_dump_5() -> DamageRoutine:
    """Rerunnable form of the prior level-5 Hex-plus-Smite hand sensitivity."""

    level = 5
    category: DprCategory = "close_burst"
    attacks = _warlock_blade_attacks(level)
    charisma = _warlock_gwm_charisma(level)
    pact_level = _warlock_pact_slot_level(level)
    pact_slots = _warlock_pact_slots(level)
    base_damage = (_dice(2, 6, "greatsword"), _dice(1, 6, "Hex"))
    smite_sequence = FirstHitAdvantageSequenceEvent(
        name="Eldritch Smite first-hit Prone Hex pact-greatsword sequence R1",
        count=attacks,
        attack_bonus=_pb(level) + charisma,
        damage=base_damage,
        flat_damage=charisma + _pb(level),
        target_ac=_target_ac(level, category),
        first_hit_rider_name="Eldritch Smite; no-save Prone grants Advantage only to the later same-turn 5-foot attack",
        first_hit_rider_damage=(_dice(1 + pact_level, 8, "Eldritch Smite"),),
        round_number=1,
    )
    ordinary_events = tuple(
        AttackEvent(
            name=f"Hex pact-greatsword Attack-action attacks R{number}",
            count=attacks,
            attack_bonus=_pb(level) + charisma,
            damage=base_damage,
            flat_damage=charisma + _pb(level),
            target_ac=_target_ac(level, category),
            round_number=number,
        )
        for number in (2, 3)
    )
    rounds = tuple(
        _round(
            number,
            actions=("Use the Attack action with the pact greatsword",),
            action_types=("attack",),
            bonus_actions=("Cast Hex with a level-3 Pact Magic slot",) if number == 1 else (),
            movement="reach and remain within 5 feet of an eligible Hex target",
            notes=(
                "Expend the second Pact Magic slot through Eldritch Smite on the first successful hit; Prone affects only the later same-turn attack."
                if number == 1
                else "No Pact Magic slot remains for another Eldritch Smite.",
            ),
        )
        for number in range(1, 4)
    )
    return DamageRoutine(
        name="Warlock 5 Pact Blade GWM Hex plus Eldritch Smite Slot-Dump Three-Round Cold Start",
        burst_window="cold_start",
        recovery="short_rest",
        range_band="close 5 ft",
        setup="round 1 bonus action casts Hex; the first successful hit spends the only remaining slot through Eldritch Smite",
        events=ordinary_events,
        first_hit_advantage_events=(smite_sequence,),
        category=category,
        level=level,
        resources=(
            "both level-3 Pact Magic slots",
            "Concentration for three rounds",
            "Great Weapon Master feat and Strength 13+",
            "3 invocations: Pact of the Blade, Thirsting Blade, Eldritch Smite",
        ),
        notes=(
            "This reproduces the prior level-5 hand-calculation premise: Hex rather than Spirit Shroud, then the sole remaining Pact slot spent through Eldritch Smite.",
            "Hex is a level-up-locked prepared spell, consumes the round-1 Bonus Action and Concentration, and cannot coexist with Spirit Shroud.",
            "Eldritch Smite is once per turn, not once per attack. Its slot fuels an invocation feature rather than casting a second spell on the Hex turn.",
            "On a Huge-or-smaller nonimmune target, the first successful hit imposes Prone without a save; only the later same-turn attack within 5 feet gains Advantage, never the triggering attack.",
            "The pact greatsword is already ready. If it must be conjured or rebound in combat, Pact of the Blade consumes the same round-1 Bonus Action as Hex.",
            "Great Weapon Master adds PB only to the two Attack-action hits. No GWM Hew attack, mastery property, Weapon Master feat, Lifedrinker, subclass feature, or item is included.",
            "The route spends all short-rest slots in one encounter and leaves none for defense, control, or another encounter; level-5 Magical Cunning restores only one after a 1-minute rite once per Long Rest.",
        ),
        option_name="Warlock",
        execution=_execution(
            rounds,
            damage_rounds=3,
            preparation_time="Hex prepared; Pact of the Blade, Thirsting Blade, and Eldritch Smite selected; GWM and Strength 13+ paid; pact greatsword already bonded/conjured and in hand",
            duration="Hex lasts up to 8 hours with Concentration; Eldritch Smite and its Prone application are instantaneous on the funded hit",
            concentration=True,
            resources=(
                _resource(
                    "Level-3 Pact Magic slot: Hex",
                    "short_rest",
                    available=pact_slots,
                    timing="setup",
                    kind="spell_slot",
                    pool="Pact Magic slots",
                ),
                _resource(
                    "Pact Magic slot expended through Eldritch Smite",
                    "short_rest",
                    available=pact_slots,
                    timing="damage",
                    kind="feature",
                    pool="Pact Magic slots",
                ),
            ),
            target_access="one Huge-or-smaller, non-Prone-immune Hex target starts visible within 90 feet and remains within 5 feet for all attacks",
            failure_points=(
                "the first attack misses, delaying both Smite and Prone until the second normal attack",
                "both attacks miss, so the Smite slot is not spent and no Prone Advantage occurs",
                "the target is larger than Huge or immune to Prone",
                "the target is not within 5 feet for the later attack",
                "the target dies and moving Hex costs a later Bonus Action",
                "Concentration on Hex is broken",
                "the full Pact Magic slot pool is unavailable or needed elsewhere",
                "the target denies melee access or the light-armored Warlock cannot safely remain in contact",
            ),
        ),
    )


def _warlock_foresight_spirit_shroud() -> DamageRoutine:
    """T4 prestart comparator; paired with the ordinary level-17 cold-start line."""

    level = 17
    category: DprCategory = "close_sustained"
    attacks = _warlock_blade_attacks(level)
    charisma = _warlock_gwm_charisma(level)
    pact_level = _warlock_pact_slot_level(level)
    pact_slots = _warlock_pact_slots(level)
    event_names = tuple(
        f"Foresight Spirit Shroud pact-greatsword attacks R{number}"
        for number in range(1, 4)
    )
    events = tuple(
        AttackEvent(
            name=event_names[number - 1],
            count=attacks,
            attack_bonus=_pb(level) + charisma,
            advantage="advantage",
            damage=(
                _dice(2, 6, "greatsword"),
                _dice(2, 8, "Spirit Shroud"),
            ),
            flat_damage=charisma + _pb(level),
            target_ac=_target_ac(level, category),
            round_number=number,
        )
        for number in range(1, 4)
    )
    lifedrinker = tuple(
        FirstHitRiderEvent(
            name=f"Lifedrinker R{number}",
            trigger_event_names=(event_names[number - 1],),
            damage=(_dice(1, 6, "Lifedrinker"),),
            round_number=number,
        )
        for number in range(1, 4)
    )
    rounds = (
        *tuple(
            ActionRound(
                phase="precombat",
                round_number=number,
                actions=(f"Continue Foresight's 1-minute casting ({number + 11}/10)",),
                action_types=("magic",),
                notes=("Ten consecutive precombat Magic actions complete the 1-minute casting time.",),
            )
            for number in range(-10, 0)
        ),
        *tuple(
            _round(
                number,
                actions=("Use the Attack action with the pact greatsword",),
                action_types=("attack",),
                bonus_actions=(f"Cast Spirit Shroud with a level-{pact_level} Pact Magic slot",) if number == 1 else (),
                movement="reach and remain within 5 feet of the target",
            )
            for number in range(1, 4)
        ),
    )
    return DamageRoutine(
        name="Warlock 17 Foresight Prestart Pact Blade GWM Spirit Shroud Three-Round Peak",
        burst_window="prebuffed",
        recovery="long_rest",
        range_band="close 5 ft",
        setup="ten precombat Magic actions cast Foresight within its 8-hour window; round 1 bonus action casts Spirit Shroud",
        events=events,
        first_hit_rider_events=lifedrinker,
        category=category,
        level=level,
        resources=(
            "fixed level-9 Mystic Arcanum: Foresight, 1/Long Rest",
            "1 level-5 Pact Magic slot",
            "Concentration for three rounds",
            "Great Weapon Master feat and Strength 13+",
            "4 Blade-package invocations",
        ),
        notes=(
            "Foresight takes 1 minute to cast, lasts 8 hours without Concentration, and grants Advantage on the Warlock's D20 Tests; every modeled attack therefore has Advantage from its first roll.",
            "The spell also imposes Disadvantage on attacks against the target, but that defensive value is not converted into DPR.",
            "Foresight must be the Warlock's fixed level-9 Mystic Arcanum choice and can be cast this way only once per Long Rest; choosing it crowds out every other level-9 arcanum for that level progression.",
            "The row is a prestart peak-only comparator. Foresight can be cast at the start of an adventuring window and remain active for 8 hours; it does not require a fresh minute of warning immediately before each encounter.",
            "It still requires one uninterrupted 1-minute/10-round casting interval somewhere inside the preceding 8-hour window. If scheduling, interruption, expiration, or prior daily use prevents that setup, use the paired level-17 cold-start Spirit Shroud row.",
            "Round 1 still pays the Spirit Shroud Bonus Action, top-level Pact slot, Concentration, 5-foot access, the full Blade invocation chain, Great Weapon Master, and Strength 13.",
            "No Eldritch Smite, GWM Hew attack, Weapon Master feat, mastery property, subclass feature, Circle Magic, or magic item is included.",
        ),
        option_name="Warlock",
        calibration_role="peak_only",
        execution=_execution(
            rounds,
            damage_rounds=3,
            precombat_setup_rounds=10,
            preparation_time="10 consecutive precombat Magic actions (1 uninterrupted minute) at any legal point within the preceding 8-hour Foresight window; fixed arcanum selected; pact greatsword already bonded and in hand",
            duration="Foresight lasts 8 hours without Concentration; Spirit Shroud lasts up to 1 minute with Concentration",
            concentration=True,
            resources=(
                _resource(
                    "Mystic Arcanum: Foresight",
                    "long_rest",
                    available=1,
                    timing="preparation",
                    kind="feature",
                    phase="precombat",
                    round_number=-1,
                    pool="Level-9 Mystic Arcanum use",
                ),
                _resource(
                    "Level-5 Pact Magic slot: Spirit Shroud",
                    "short_rest",
                    available=pact_slots,
                    timing="setup",
                    kind="spell_slot",
                    pool="Pact Magic slots",
                ),
            ),
            target_access="after the 1-minute prestart cast, one target remains within 5 feet for every advantaged pact-greatsword attack",
            failure_points=(
                "no uninterrupted 1-minute casting interval was scheduled within the still-active 8-hour Foresight window, or the spell expired",
                "Foresight was not selected as the fixed level-9 Mystic Arcanum or its daily use was spent",
                "one or more advantaged weapon attacks still miss",
                "the target denies or leaves 5-foot melee access",
                "Concentration on Spirit Shroud is broken",
                "the Pact Magic slot is unavailable or needed for control/defense",
                "the pact bond has ended or the weapon is unavailable",
                "the Warlock cannot safely maintain contact in light armor",
            ),
        ),
    )


def _warlock_hex_eldritch_blast(level: int) -> DamageRoutine:
    category: DprCategory = "ranged_sustained"
    beams = _cantrip_dice(level)
    events = tuple(
        AttackEvent(
            name=f"Hex Agonizing Eldritch Blast R{number}",
            count=beams,
            attack_bonus=_pb(level) + _ability_mod(level),
            damage=(_dice(1, 10, "Eldritch Blast"), _dice(1, 6, "Hex")),
            flat_damage=_ability_mod(level),
            target_ac=_target_ac(level, category),
            round_number=number,
        )
        for number in range(1, 4)
    )
    rounds = tuple(
        _round(
            number,
            actions=("Cast Eldritch Blast",),
            action_types=("magic",),
            bonus_actions=("Cast Hex",) if number == 1 else (),
        )
        for number in range(1, 4)
    )
    pact_level = {4: 2, 5: 3, 11: 5, 17: 5}[level]
    pact_slots = {4: 2, 5: 2, 11: 3, 17: 4}[level]
    hex_duration = {4: "4 hours", 5: "8 hours", 11: "24 hours", 17: "24 hours"}[level]
    return DamageRoutine(
        name=f"Warlock {level} Hex Agonizing Eldritch Blast Three-Round Sustained",
        burst_window="sustained",
        recovery="short_rest",
        range_band="ranged 90-foot setup, 120-foot attack range",
        setup="round 1 bonus action Hex",
        events=events,
        category=category,
        level=level,
        resources=(f"1 level-{pact_level} Pact Magic slot",),
        notes=("Agonizing Blast adds Charisma to every Eldritch Blast beam; no other Invocation rider is included.",),
        option_name="Warlock",
        execution=_execution(
            rounds,
            damage_rounds=3,
            duration=f"Hex lasts up to {hex_duration} at Pact slot level {pact_level}",
            concentration=True,
            resources=(
                _resource(
                    f"Level-{pact_level} Pact Magic slot",
                    "short_rest",
                    available=pact_slots,
                    timing="setup",
                    kind="spell_slot",
                    pool="Pact Magic slots",
                ),
            ),
            target_access="the Hex target starts within 90 feet and remains within 120 feet",
            failure_points=(
                "Concentration on Hex is broken",
                "Hex target falls and moving Hex costs a later bonus action",
                "one or more beams miss",
            ),
        ),
    )


def _artificer_elemental_gem_cold_start() -> DamageRoutine:
    level = 10
    category: DprCategory = "ranged_sustained"
    events: list[AttackEvent] = []
    for number in range(1, 4):
        events.append(
            AttackEvent(
                name=f"Earth Elemental Rock Launch R{number}",
                count=2,
                attack_bonus=8,
                damage=(_dice(1, 6, "Rock Launch"),),
                flat_damage=5,
                target_ac=_target_ac(level, category),
                round_number=number,
            )
        )
        if number >= 2:
            events.append(
                AttackEvent(
                    name=f"Artificer Fire Bolt R{number}",
                    count=1,
                    attack_bonus=_pb(level) + _ability_mod(level),
                    damage=(_dice(_cantrip_dice(level), 10, "Fire Bolt"),),
                    target_ac=_target_ac(level, category),
                    round_number=number,
                )
            )
    rounds = (
        _round(
            1,
            actions=("Utilize and break Yellow Diamond Elemental Gem",),
            action_types=("other",),
            notes=("The summoned Earth Elemental takes its turn immediately after the Artificer on the same initiative.",),
        ),
        _round(
            2,
            actions=("Cast Fire Bolt",),
            action_types=("magic",),
            notes=("The Earth Elemental follows with Multiattack: two Rock Launch attacks.",),
        ),
        _round(
            3,
            actions=("Cast Fire Bolt",),
            action_types=("magic",),
            notes=("The Earth Elemental follows with Multiattack: two Rock Launch attacks.",),
        ),
    )
    return DamageRoutine(
        name="Artificer 10 Yellow Diamond Earth Elemental Gem Cold Start",
        burst_window="cold_start",
        recovery="long_rest",
        range_band="summon adjacent to the gem; Rock Launch 60 ft, Fire Bolt 120 ft",
        setup="round 1 action consumes the gem; the elemental still attacks immediately afterward",
        events=tuple(events),
        category=category,
        level=level,
        resources=(
            "1 of 6 known Replicate Magic Item plans",
            "1 of 4 replicated-item capacities allocated after the Long Rest",
            "Yellow Diamond Elemental Gem consumed",
        ),
        notes=(
            "At Artificer 10, an Uncommon non-cursed wondrous-item plan can replicate the Elemental Gem.",
            "The gem needs no combat Concentration or command action; its Earth Elemental lasts up to 1 hour.",
            "The round-1 Artificer action is fully charged instead of assuming a pre-broken gem.",
        ),
        option_name="Artificer",
        execution=_execution(
            rounds,
            damage_rounds=3,
            preparation_time="created after the preceding Long Rest as one of four replicated items; no precombat action",
            duration="summoned Earth Elemental lasts up to 1 hour without Concentration",
            resources=(
                _resource(
                    "Yellow Diamond Elemental Gem",
                    "long_rest",
                    available=1,
                    timing="setup",
                    kind="item",
                ),
            ),
            target_access="an unoccupied summoning space exists near the gem; the elemental sees targets within 60 feet",
            failure_points=(
                "the gem plan or daily replicated-item capacity was allocated elsewhere",
                "no legal nearby summoning space exists",
                "the elemental is killed, incapacitated, controlled, or cannot see a target",
                "Rock Launch or Fire Bolt attacks miss",
            ),
        ),
    )


def _top_full_caster_slot(level: int) -> tuple[int, int]:
    """Return the highest slot level and its available uses at a sample level."""

    return {
        4: (2, 3),
        5: (3, 2),
        11: (6, 1),
        17: (9, 1),
    }[level]


def _sorcerer_spellfire_flare(level: int) -> DamageRoutine:
    """FRHoF ranged-burst route; every blast is a separate spell attack."""

    category: DprCategory = "ranged_burst"
    slot_level, available = _top_full_caster_slot(level)
    slot_label = _ordinal(slot_level)
    return DamageRoutine(
        name=f"Sorcerer {level} Innate Sorcery Spellfire Flare (咒火闪焰) {slot_level} Cold Start",
        burst_window="cold_start",
        recovery="long_rest",
        range_band="ranged 60 ft; ignores Half and Three-Quarters Cover",
        setup="same-round Bonus Action Innate Sorcery and action Spellfire Flare",
        events=(
            AttackEvent(
                name=f"Spellfire Flare (咒火闪焰) level-{slot_level} blasts",
                count=slot_level,
                attack_bonus=_pb(level) + _ability_mod(level),
                advantage="advantage",
                damage=(_dice(2, 10, "Spellfire Flare radiant"),),
                target_ac=_target_ac(level, category),
            ),
        ),
        category=category,
        level=level,
        resources=("1 Innate Sorcery use", f"1 {slot_label}-level spell slot"),
        notes=(
            f"A level-{slot_level} slot creates {slot_level} blasts; each blast makes its own ranged spell attack and may choose the same or a different target.",
            "The one-target burst reference places every blast on one legal target; this is not automatic shared hit resolution.",
            "Spellfire Flare ignores Half and Three-Quarters Cover, but not Total Cover or the 60-foot range limit.",
            "Spellfire Flare must already be on the Sorcerer's level-up-locked prepared-spell list; no precombat action is assumed.",
            "No Metamagic option, Sorcery Point, Circle Magic, or precombat setup is used.",
            *(
                ("The ledger pays one direct Innate Sorcery use rather than the level-7 Sorcery Incarnate 2-SP fallback.",)
                if level >= 7
                else ()
            ),
            *(
                (f"Sorcerous Restoration can restore up to {level // 2} spent Sorcery Points after one Short Rest per Long Rest, but it restores neither the direct Innate use nor this spell slot.",)
                if level >= 5
                else ()
            ),
        ),
        option_name="Sorcerer",
        execution=_execution(
            (
                _round(
                    1,
                    actions=(f"Cast Spellfire Flare (咒火闪焰) with a level-{slot_level} slot",),
                    action_types=("magic",),
                    bonus_actions=("Activate Innate Sorcery",),
                ),
            ),
            preparation_time=(
                "Spellfire Flare (咒火闪焰) must already be on the Sorcerer's prepared-spell list; "
                "a Sorcerer can replace only one prepared spell when gaining a Sorcerer level; no precombat action"
            ),
            duration="Spellfire Flare is instantaneous; Innate Sorcery lasts 1 minute without Concentration",
            resources=(
                _resource("Innate Sorcery", "long_rest", available=2, timing="setup"),
                _resource(
                    f"{slot_label}-level spell slot",
                    "long_rest",
                    available=available,
                    kind="spell_slot",
                    pool=f"{slot_label}-level spell slots",
                ),
            ),
            target_access="one visible target is within 60 feet and outside Total Cover; every blast is directed at it",
            failure_points=(
                "one or more separate spell attacks miss despite Advantage",
                "the target is beyond 60 feet or behind Total Cover",
                "radiant resistance or immunity applies",
                "the highest-level slot or a direct Innate Sorcery use is unavailable",
            ),
        ),
    )


def _sorcerer_blade_of_disaster() -> DamageRoutine:
    """Current FRHoF printing; the older TCE spell text is not used."""

    level = 17
    category: DprCategory = "close_sustained"
    events: list[AttackEvent] = []
    for number in range(1, 4):
        events.extend(
            (
                AttackEvent(
                    name=f"Blade of Disaster (灾厄之刃) melee spell attacks R{number}",
                    count=2,
                    attack_bonus=_pb(level) + _ability_mod(level),
                    damage=(_dice(10, 6, "Blade of Disaster force"),),
                    crit_min=18,
                    target_ac=_target_ac(level, category),
                    round_number=number,
                ),
                AttackEvent(
                    name=f"Fire Bolt action R{number}",
                    count=1,
                    attack_bonus=_pb(level) + _ability_mod(level),
                    damage=(_dice(4, 10, "Fire Bolt"),),
                    target_ac=_target_ac(level, category),
                    round_number=number,
                ),
            )
        )
    rounds = (
        _round(
            1,
            actions=("Cast Fire Bolt",),
            action_types=("magic",),
            bonus_actions=("Cast Blade of Disaster (灾厄之刃) with a level-9 slot and immediately make two attacks",),
        ),
        *tuple(
            _round(
                number,
                actions=("Cast Fire Bolt",),
                action_types=("magic",),
                bonus_actions=("Move Blade of Disaster up to 60 feet and make two attacks",),
            )
            for number in (2, 3)
        ),
    )
    return DamageRoutine(
        name="Sorcerer 17 FRHoF Blade of Disaster (灾厄之刃) Fire Bolt Three-Round Close Spell Pressure",
        burst_window="sustained",
        recovery="long_rest",
        range_band="remote close effect: caster places within 60 ft; blade makes melee spell attacks within its reach",
        setup="round 1 Bonus Action casts and immediately makes two attacks; action Fire Bolt is paid in the same cold-start turn",
        events=tuple(events),
        category=category,
        level=level,
        resources=("1 level-9 spell slot", "Concentration for three rounds", "Bonus Action every round"),
        notes=(
            "This row uses the current FRHoF printing, not the superseded TCE text: each hit deals 10d6 Force, and the melee spell attacks score a normal 2024 critical hit on 18-20.",
            "The spell makes two attacks immediately on the casting Bonus Action and two more whenever the Bonus Action moves it on later turns; the action remains available for Fire Bolt.",
            "Cold start does not pre-activate Innate Sorcery. Sacrificing round 2's two blade attacks to activate Innate makes only round 3's blade attacks advantaged and lowers the three-round result from 66.8 to about 62.092 DPR.",
            "No Innate Sorcery use, Metamagic option, or Sorcery Point is therefore charged in the better three-round route.",
            "Blade of Disaster and Fire Bolt must already be selected on the Sorcerer's level-up-locked spell and cantrip lists.",
            "The 60-foot remote blade avoids normal caster contact risk, but each damaging attack is a melee spell attack made from the blade's position; record the exact range instead of treating it as a weapon role.",
            "This is close-effect spell DPR only. It grants no weapon proficiency, Weapon Mastery, Extra Attack, Charisma weapon attack, or durable melee-weapon function.",
            "The unique level-9 slot, Concentration, and every-turn Bonus Action compete with Wish-class magic, other concentration spells, Innate Sorcery activation, Quickened Spell, and mobility tools.",
        ),
        option_name="Sorcerer",
        execution=_execution(
            rounds,
            damage_rounds=3,
            preparation_time=(
                "Blade of Disaster (灾厄之刃) must already be on the Sorcerer's prepared-spell list under the current FRHoF printing; "
                "Fire Bolt selected as a Sorcerer cantrip; no precombat action or Innate Sorcery activation"
            ),
            duration="Blade of Disaster lasts up to 1 minute with Concentration; Fire Bolt is instantaneous",
            concentration=True,
            resources=(
                _resource(
                    "Level-9 spell slot",
                    "long_rest",
                    available=1,
                    timing="setup",
                    kind="spell_slot",
                    pool="Level-9 spell slots",
                ),
            ),
            target_access=(
                "a visible target is within 60 feet for initial placement; on later turns the blade can move up to 60 feet and remain "
                "within melee reach while the caster also has a clear Fire Bolt line"
            ),
            failure_points=(
                "Concentration is broken",
                "the unique level-9 slot is unavailable or reserved for a stronger encounter- or campaign-level effect",
                "the target moves farther than the blade's 60-foot repositioning can follow",
                "the caster needs the Bonus Action for Innate Sorcery, Quickened Spell, or another feature",
                "one or more blade or Fire Bolt attacks miss",
                "Force or Fire resistance or immunity applies",
            ),
        ),
    )


def _sorcerer_shadow_blade(level: int) -> DamageRoutine:
    """A real melee-weapon fallback, deliberately scored without dim-light Advantage."""

    category: DprCategory = "close_sustained"
    slot_level, available, damage_dice = {
        4: (2, 3, 2),
        5: (3, 2, 3),
        11: (5, 2, 4),
        17: (7, 1, 5),
    }[level]
    events = tuple(
        AttackEvent(
            name=f"Shadow Blade (幽影刃) melee attack R{number}",
            count=1,
            attack_bonus=_pb(level) + 2,
            damage=(_dice(damage_dice, 8, "Shadow Blade (幽影刃) psychic"),),
            flat_damage=2,
            target_ac=_target_ac(level, category),
            round_number=number,
        )
        for number in range(1, 4)
    )
    rounds = tuple(
        _round(
            number,
            actions=("Attack once with Shadow Blade (幽影刃)",),
            action_types=("attack",),
            bonus_actions=(f"Cast Shadow Blade (幽影刃) with a level-{slot_level} slot",) if number == 1 else (),
        )
        for number in range(1, 4)
    )
    return DamageRoutine(
        name=f"Sorcerer {level} Shadow Blade (幽影刃) {slot_level} Three-Round Melee",
        burst_window="sustained",
        recovery="long_rest",
        range_band="close 5 ft",
        setup="round 1 Bonus Action casts Shadow Blade (幽影刃); the same-turn action makes one weapon attack",
        events=events,
        category=category,
        level=level,
        resources=(f"1 level-{slot_level} spell slot", "Concentration for three rounds"),
        notes=(
            f"A level-{slot_level} slot is the least costly slot that supplies {damage_dice}d8 at this sample level; a higher slot at the next no-improvement breakpoint is not burned for the same damage.",
            "The attack uses fixed Dexterity 14 (+2), not Charisma. The base Sorcerer has no Extra Attack and therefore makes only one weapon attack per action.",
            "No dim-light or darkness Advantage is assumed; that conditional ceiling is not folded into the default route.",
            "The conjured blade has no listed monetary value, so it is not assumed to satisfy True Strike's material requirement for a weapon worth at least 1 CP.",
            "Innate Sorcery does not enhance this weapon attack, and its round-1 Bonus Action conflicts with casting Shadow Blade (幽影刃). No Innate use, Metamagic option, or Sorcery Point is charged.",
            "This is a mathematical weapon fallback, not evidence that the Sorcerer fills a durable melee role: it commits Concentration and a high-level slot while a d6, unarmored base caster remains in enemy reach.",
            "Shadow Blade (幽影刃) must already be on the Sorcerer's level-up-locked prepared-spell list; no precombat cast is assumed.",
        ),
        option_name="Sorcerer",
        execution=_execution(
            rounds,
            damage_rounds=3,
            preparation_time=(
                "Shadow Blade (幽影刃) must already be on the Sorcerer's prepared-spell list; "
                "a Sorcerer can replace only one prepared spell when gaining a Sorcerer level; Dexterity 14 assumed"
            ),
            duration="Shadow Blade (幽影刃) lasts up to 1 minute with Concentration",
            concentration=True,
            resources=(
                _resource(
                    f"Level-{slot_level} spell slot",
                    "long_rest",
                    available=available,
                    timing="setup",
                    kind="spell_slot",
                    pool=f"Level-{slot_level} spell slots",
                ),
            ),
            target_access="one target remains within 5 feet for one melee weapon attack on each of three turns",
            failure_points=(
                "Concentration is broken and the conjured weapon disappears",
                "the target leaves 5-foot reach or the Sorcerer cannot safely enter it",
                "the fixed-Dexterity weapon attacks miss",
                "psychic resistance or immunity applies",
                "the required spell slot is unavailable or needed for a stronger caster function",
                "opportunity attacks or enemy focus punish the d6, unarmored base caster",
            ),
        ),
    )


def _sorcerer_quickened_true_strike(level: int, *, ranged: bool) -> DamageRoutine:
    """Three-round cantrip nova; two level-0 spells in a turn spend no spell slots."""

    category: DprCategory = "ranged_sustained" if ranged else "close_sustained"
    weapon = "light crossbow" if ranged else "greatclub"
    range_band = "ranged 80 ft normal range" if ranged else "close 5 ft"
    attack_counts = (1, 2, 2)
    radiant_dice = _cantrip_dice(level) - 1
    damage = [_dice(1, 8, weapon)]
    if radiant_dice:
        damage.append(_dice(radiant_dice, 6, "True Strike radiant"))
    events = tuple(
        AttackEvent(
            name=f"Quickened True Strike {weapon} attacks R{number}",
            count=count,
            attack_bonus=_pb(level) + _ability_mod(level),
            advantage="advantage",
            damage=tuple(damage),
            flat_damage=_ability_mod(level),
            target_ac=_target_ac(level, category),
            round_number=number,
        )
        for number, count in enumerate(attack_counts, 1)
    )
    rounds = tuple(
        _round(
            number,
            actions=(f"Cast True Strike and make its {weapon} attack",),
            action_types=("magic",),
            bonus_actions=("Activate Innate Sorcery",)
            if number == 1
            else (f"Spend 2 Sorcery Points to Quickened Spell True Strike and make its {weapon} attack",),
        )
        for number, count in enumerate(attack_counts, 1)
    )
    sorcery_points_spent = 4
    resource_uses: list[ResourceUse] = [
        _resource("Innate Sorcery", "long_rest", available=2, timing="setup"),
        *[
        _resource(
            "Quickened Spell",
            "long_rest",
            amount=2,
            available=level,
            round_number=number,
            pool="Sorcery Points",
        )
        for number, count in enumerate(attack_counts, 1)
        if count == 2
        ],
    ]
    if ranged:
        resource_uses.extend(
            _resource(
                "Light crossbow bolts",
                "encounter_low_cost",
                amount=count,
                available=20,
                kind="other",
                round_number=number,
                pool="carried crossbow bolts",
            )
            for number, count in enumerate(attack_counts, 1)
        )
    pool_note = {
        4: "At level 4 this spends all 4 Sorcery Points.",
        5: "At level 5 this spends 4 of 5 Sorcery Points.",
        11: "At level 11 this spends 4 of 11 Sorcery Points.",
        17: "At level 17 this spends 4 of 17 Sorcery Points; those four points still cannot also fuel other Metamagic or slot creation.",
    }[level]
    access_note = (
        "The Loading property permits one bolt whenever an action or Bonus Action is used to fire; these are two separate True Strike casts, not two attacks inside one action."
        if ranged
        else "The close version must enter and remain in 5-foot reach, adding contact, opportunity-attack, and d6-caster survival costs that the raw rank cannot express."
    )
    failure_points = [
        "one or more spell-granted weapon attacks miss",
        "the Sorcerer needs the Bonus Action for another feature or spell",
        "the Sorcery Point pool has already been spent",
        "a direct Innate Sorcery use is unavailable",
        "the target leaves the weapon's legal range",
    ]
    if ranged:
        failure_points.extend(("cover degrades the weapon attacks", "crossbow bolts run out"))
    else:
        failure_points.extend(
            (
                "the Sorcerer cannot safely enter or remain in 5-foot reach",
                "opportunity attacks or enemy focus punish the d6, unarmored base caster",
            )
        )
    return DamageRoutine(
        name=f"Sorcerer {level} Innate Sorcery Quickened True Strike {weapon.title()} Three-Round {'Ranged' if ranged else 'Melee'}",
        burst_window="sustained",
        recovery="long_rest",
        range_band=range_band,
        setup="round 1 Bonus Action activates Innate Sorcery; rounds 2-3 pay Quickened Spell inside the scored window",
        events=events,
        category=category,
        level=level,
        resources=(
            "1 Innate Sorcery use",
            f"{sorcery_points_spent} Sorcery Points",
            *((f"{sum(attack_counts)} light crossbow bolts",) if ranged else ()),
        ),
        notes=(
            "True Strike and its Quickened copy are both level-0 spells. The 2024 one-spell-slot-per-turn rule is therefore not triggered, and each cast grants one separate weapon attack.",
            "Quickened Spell must be selected as a Metamagic option, and True Strike must be selected as a Sorcerer cantrip; both are level-up build commitments rather than daily setup.",
            "Under the 2024 text, True Strike's weapon attack is an attack roll made as part of a Sorcerer spell the character cast, so Innate Sorcery grants Advantage to that embedded attack. The +1 save DC is irrelevant.",
            "Cold start spends the round-1 Bonus Action on Innate Sorcery, so only one True Strike attack occurs that turn; rounds 2-3 use action plus Quickened cantrip for two advantaged attacks each.",
            "The base Sorcerer has no Weapon Mastery or Extra Attack; every scored attack exists only because a separate True Strike was cast.",
            pool_note,
            "Spent Sorcery Points cannot simultaneously power other Metamagic or Flexible Casting slot creation in this encounter.",
            *(
                (f"Sorcerous Restoration can restore up to {level // 2} spent Sorcery Points after one Short Rest, once per Long Rest; it does not reduce the in-encounter spend.",)
                if level >= 5
                else ()
            ),
            access_note,
            "Its threshold result is mathematical damage pressure, not standalone evidence for a Sorcerer weapon-role functional rank.",
        ),
        option_name="Sorcerer",
        execution=_execution(
            rounds,
            damage_rounds=3,
            preparation_time=f"True Strike selected as a Sorcerer cantrip; Quickened Spell selected as a Metamagic option; {weapon} acquired",
            duration="Innate Sorcery lasts 1 minute without Concentration; each True Strike is instantaneous",
            resources=tuple(resource_uses),
            target_access=(
                "one target remains within the light crossbow's 80-foot normal range for every attack"
                if ranged
                else "one target remains within 5 feet for every spell-granted greatclub attack"
            ),
            failure_points=tuple(failure_points),
        ),
    )


def _sorcerer_otherworldly_guise(level: int, *, ranged: bool) -> DamageRoutine:
    """TCE compatibility route that exposes its granted two-attack action."""

    if level not in (11, 17):
        raise ValueError("Tasha's Otherworldly Guise route is sampled only at levels 11 and 17")
    category: DprCategory = "ranged_sustained" if ranged else "close_sustained"
    weapon = "shortbow" if ranged else "greatclub"
    weapon_die = 6 if ranged else 8
    range_band = "ranged 80 ft normal range" if ranged else "close 5 ft"
    radiant_dice = _cantrip_dice(level) - 1
    events: list[AttackEvent] = []
    for number in range(1, 4):
        events.append(
            AttackEvent(
                name=f"Tasha's Otherworldly Guise {weapon} Attack-action attacks R{number}",
                count=2,
                attack_bonus=_pb(level) + _ability_mod(level),
                damage=(_dice(1, weapon_die, weapon),),
                flat_damage=_ability_mod(level),
                target_ac=_target_ac(level, category),
                round_number=number,
            )
        )
        if number >= 2:
            events.append(
                AttackEvent(
                    name=f"Quickened True Strike {weapon} attack R{number}",
                    count=1,
                    attack_bonus=_pb(level) + _ability_mod(level),
                    damage=(_dice(1, weapon_die, weapon), _dice(radiant_dice, 6, "True Strike radiant")),
                    flat_damage=_ability_mod(level),
                    target_ac=_target_ac(level, category),
                    round_number=number,
                )
            )
    rounds = (
        _round(
            1,
            actions=(f"Use the Attack action for two {weapon} attacks",),
            action_types=("attack",),
            bonus_actions=("Cast Tasha's Otherworldly Guise (塔莎超凡形态) with a level-6 slot",),
        ),
        *tuple(
            _round(
                number,
                actions=(f"Use the Attack action for two {weapon} attacks",),
                action_types=("attack",),
                bonus_actions=(f"Spend 2 Sorcery Points to Quickened Spell True Strike and make its {weapon} attack",),
            )
            for number in (2, 3)
        ),
    )
    resource_uses: list[ResourceUse] = [
        _resource(
            "Level-6 spell slot",
            "long_rest",
            available=1,
            timing="setup",
            kind="spell_slot",
            pool="Level-6 spell slots",
        ),
        _resource(
            "500 GP object engraved with a symbol of the Outer Planes",
            "reusable",
            available=1,
            timing="setup",
            kind="item",
            pool="Tasha's Otherworldly Guise material component",
        ),
        _resource(
            "Quickened Spell",
            "long_rest",
            amount=2,
            available=level,
            round_number=2,
            pool="Sorcery Points",
        ),
        _resource(
            "Quickened Spell",
            "long_rest",
            amount=2,
            available=level,
            round_number=3,
            pool="Sorcery Points",
        ),
    ]
    if ranged:
        resource_uses.extend(
            _resource(
                "Shortbow arrows",
                "encounter_low_cost",
                amount=count,
                available=20,
                kind="other",
                round_number=number,
                pool="carried arrows",
            )
            for number, count in enumerate((2, 3, 3), 1)
        )
    access_note = (
        "The shortbow is a simple ranged weapon without Loading; it still consumes eight arrows and needs both hands while attacking."
        if ranged
        else "The +2 AC, 40-foot Fly Speed, and selected immunities improve access and survival, but do not erase the d6 caster's contact and Concentration risks."
    )
    failure_points = [
        "Concentration is broken and the two-attack action, Charisma weapon attacks, defenses, and flight end",
        "the only level-6 slot is unavailable",
        "the required nonconsumed 500 GP engraved object was not acquired or is inaccessible",
        "the 4 Sorcery Points or Quickened Spell option are unavailable",
        "one or more weapon attacks miss",
        "the target leaves the weapon's legal range",
    ]
    if ranged:
        failure_points.extend(("cover degrades the attacks", "arrows run out"))
    else:
        failure_points.extend(
            (
                "the Sorcerer cannot safely enter or remain in 5-foot reach",
                "opportunity attacks or enemy focus break Concentration",
            )
        )
    return DamageRoutine(
        name=f"Sorcerer {level} Tasha's Otherworldly Guise (塔莎超凡形态) {weapon.title()} Three-Round {'Ranged' if ranged else 'Melee'}",
        burst_window="sustained",
        recovery="long_rest",
        range_band=range_band,
        setup="round 1 Bonus Action casts the guise; its granted Attack action supplies two same-turn weapon attacks",
        events=tuple(events),
        category=category,
        level=level,
        resources=(
            "1 level-6 spell slot",
            "4 Sorcery Points",
            "Concentration for three rounds",
            "nonconsumed 500 GP engraved material component",
            *(("8 arrows",) if ranged else ()),
        ),
        notes=(
            "Tasha's Otherworldly Guise lets every weapon attack use Charisma for attack and damage and makes the attacks magical.",
            "The spell lets the Attack action make two attacks and explicitly does not stack with Extra Attack; the base Sorcerer has no Extra Attack or Weapon Mastery anyway.",
            "Round 1 pays the Bonus Action level-6 cast and takes the granted two-attack action. Rounds 2-3 add one separate Quickened True Strike cantrip attack for 2 Sorcery Points each.",
            "The 2024 one-spell-slot-per-turn rule is satisfied: only the round-1 guise expends a slot, and later Quickened True Strike casts are level 0.",
            "Innate Sorcery is not activated because every Bonus Action is already committed. It would grant Advantage to a later True Strike attack made as part of that Sorcerer spell, but not to the guise's ordinary Attack-action weapon attacks; sacrificing a whole round-2 Quickened attack to activate it for only round 3 does not repay the cold-start cost.",
            "The 500 GP object engraved with an Outer Planes symbol is required but not consumed. A spellcasting focus cannot replace this costly component.",
            "Tasha's Otherworldly Guise must already be on the Sorcerer's level-up-locked prepared-spell list; True Strike and Quickened Spell are additional level-up choices.",
            f"Sorcerous Restoration can restore up to {level // 2} spent Sorcery Points after one Short Rest, once per Long Rest; it does not restore the level-6 slot or discount the combat spend.",
            access_note,
            "This sensitivity line exposes the spell's weapon action economy. Its threshold result is mathematical pressure, not proof that the Sorcerer owns a sustained weapon-role niche.",
        ),
        option_name="Sorcerer",
        execution=_execution(
            rounds,
            damage_rounds=3,
            preparation_time=(
                "Tasha's Otherworldly Guise (塔莎超凡形态) already on the Sorcerer's prepared-spell list; "
                f"True Strike cantrip and Quickened Spell selected; {weapon} and nonconsumed 500 GP engraved material component acquired"
            ),
            duration="Tasha's Otherworldly Guise lasts up to 1 minute with Concentration; each True Strike is instantaneous",
            concentration=True,
            resources=tuple(resource_uses),
            target_access=(
                "one target remains within the shortbow's 80-foot normal range for eight attacks across three turns"
                if ranged
                else "one target remains within 5 feet for eight greatclub attacks across three turns"
            ),
            failure_points=tuple(failure_points),
        ),
    )


def _sorcerer_arcane_apotheosis_true_strike() -> DamageRoutine:
    """Level-20 endpoint so the level-17 sample does not hide the capstone ceiling."""

    level = 20
    category: DprCategory = "close_sustained"
    attack_counts = (1, 2, 2)
    events = tuple(
        AttackEvent(
            name=f"Arcane Apotheosis True Strike greatclub attacks R{number}",
            count=count,
            attack_bonus=_pb(level) + _ability_mod(level),
            advantage="advantage",
            damage=(_dice(1, 8, "greatclub"), _dice(3, 6, "True Strike radiant")),
            flat_damage=_ability_mod(level),
            target_ac=_target_ac(level, category),
            round_number=number,
        )
        for number, count in enumerate(attack_counts, 1)
    )
    rounds = (
        _round(
            1,
            actions=("Cast True Strike and make its greatclub attack",),
            action_types=("magic",),
            bonus_actions=("Activate Innate Sorcery",),
        ),
        *tuple(
            _round(
                number,
                actions=("Cast True Strike and make its greatclub attack",),
                action_types=("magic",),
                bonus_actions=("Arcane Apotheosis: Quickened Spell True Strike for 0 Sorcery Points",),
            )
            for number in (2, 3)
        ),
    )
    return DamageRoutine(
        name="Sorcerer 20 Arcane Apotheosis Quickened True Strike Greatclub Three-Round Melee",
        burst_window="sustained",
        recovery="long_rest",
        range_band="close 5 ft",
        setup="round 1 Bonus Action activates Innate Sorcery; Arcane Apotheosis supplies one free Metamagic on rounds 2-3",
        events=events,
        category=category,
        level=level,
        resources=("1 Innate Sorcery use", "0 Sorcery Points"),
        notes=(
            "This is a level-20-only endpoint, not a benefit possessed by the sampled level-17 Sorcerer.",
            "Arcane Apotheosis makes one Metamagic option per turn free while Innate Sorcery is active. The round-1 Bonus Action is already spent activating Innate Sorcery, so cold start yields one attack, then two attacks on rounds 2 and 3.",
            "Under the 2024 text, every True Strike weapon attack is made as part of a Sorcerer spell the character cast, so active Innate Sorcery grants Advantage to all five embedded attacks.",
            "No Sorcery Points, spell slots, Weapon Mastery, Extra Attack, precombat activation, or Concentration are assumed.",
            "The result is capstone mathematical pressure only; five greatclub attacks over three adjacent turns do not establish a durable melee role.",
        ),
        option_name="Sorcerer",
        execution=_execution(
            rounds,
            damage_rounds=3,
            preparation_time="level 20 Arcane Apotheosis; True Strike selected as a Sorcerer cantrip; Quickened Spell selected as a Metamagic option; greatclub acquired",
            duration="Innate Sorcery lasts 1 minute without Concentration; each True Strike is instantaneous",
            resources=(
                _resource("Innate Sorcery", "long_rest", available=2, timing="setup"),
            ),
            target_access="one target remains within 5 feet for five spell-granted greatclub attacks across three turns",
            failure_points=(
                "one or more spell-granted weapon attacks miss",
                "the target leaves 5-foot reach",
                "Innate Sorcery is unavailable on the cold-start turn",
                "the Sorcerer cannot safely enter or remain in enemy reach",
                "opportunity attacks or enemy focus punish the d6, unarmored base caster",
            ),
        ),
    )


def _scorching_ray_burst(class_name: str, level: int) -> DamageRoutine:
    category: DprCategory = "ranged_burst"
    slot_level, available = _top_full_caster_slot(level)
    slot_label = _ordinal(slot_level)
    rays = slot_level + 1
    sorcerer = class_name == "Sorcerer"
    wizard = class_name == "Wizard"
    preparation_time = (
        "Scorching Ray must already be on the Sorcerer's prepared-spell list; a Sorcerer can replace only one prepared spell when gaining a Sorcerer level; no precombat action"
        if sorcerer
        else "Scorching Ray must be in the Wizard's spellbook and prepared; no precombat action"
    )
    bonus_actions = ("Activate Innate Sorcery",) if sorcerer else ()
    ledger_resources: list[ResourceUse] = []
    resource_labels: list[str] = []
    if sorcerer:
        ledger_resources.append(_resource("Innate Sorcery", "long_rest", available=2, timing="setup"))
        resource_labels.append("1 Innate Sorcery use")
    ledger_resources.append(
        _resource(
            f"{slot_label}-level spell slot",
            "long_rest",
            available=available,
            kind="spell_slot",
            pool=f"{slot_label}-level spell slots",
        )
    )
    resource_labels.append(f"1 {slot_label}-level spell slot")
    return DamageRoutine(
        name=f"{class_name} {level} {'Innate Sorcery ' if sorcerer else ''}Scorching Ray {slot_level} Cold Start",
        burst_window="cold_start",
        recovery="long_rest",
        range_band="ranged 120 ft",
        setup="Innate Sorcery bonus action on the damage turn" if sorcerer else "none",
        events=(
            AttackEvent(
                name=f"Scorching Ray {slot_level}",
                count=rays,
                attack_bonus=_pb(level) + _ability_mod(level),
                advantage="advantage" if sorcerer else "normal",
                damage=(_dice(2, 6, "Scorching Ray"),),
                target_ac=_target_ac(level, category),
            ),
        ),
        category=category,
        level=level,
        resources=tuple(resource_labels),
        notes=(
            f"The level-{slot_level} slot creates {rays} rays.",
            (
                "Innate Sorcery grants Advantage to every Sorcerer spell attack."
                if sorcerer
                else "No pre-cast advantage source or subclass feature is assumed."
            ),
            *(
                ("Scorching Ray must be in the Wizard's spellbook and prepared; setup 'none' means no combat-round setup action.",)
                if wizard
                else ()
            ),
            *(
                (
                    "Scorching Ray must already be on the Sorcerer's level-up-locked prepared-spell list; setup does not mean a daily list rebuild.",
                    "No Metamagic option or Sorcery Point is used; the Bonus Action is spent only on Innate Sorcery.",
                    *(
                        ("The ledger pays one direct Innate Sorcery use rather than the level-7 Sorcery Incarnate 2-SP fallback.",)
                        if level >= 7
                        else ()
                    ),
                    *(
                        (f"Sorcerous Restoration can restore up to {level // 2} spent Sorcery Points after one Short Rest per Long Rest, but neither restores the direct Innate use nor discounts this spell slot.",)
                        if level >= 5
                        else ()
                    ),
                )
                if sorcerer
                else ()
            ),
            *(
                (f"Once per Long Rest, Arcane Recovery can restore one expended level-{slot_level} slot after a Short Rest at this level.",)
                if wizard and level <= 5
                else ()
            ),
        ),
        option_name=class_name,
        execution=_execution(
            (
                _round(
                    1,
                    actions=(f"Cast Scorching Ray with a level-{slot_level} slot",),
                    action_types=("magic",),
                    bonus_actions=bonus_actions,
                ),
            ),
            preparation_time=preparation_time,
            duration="Scorching Ray is instantaneous; Innate Sorcery lasts 1 minute without Concentration" if sorcerer else "instantaneous",
            resources=tuple(ledger_resources),
            target_access="one target within 120 feet receives all rays; line of effect is clear",
            failure_points=("one or more rays miss", "fire resistance or immunity applies", "top-level slot is unavailable"),
        ),
    )


def _instant_save_spell(
    class_name: str,
    spell_name: str,
    level: int,
    category: DprCategory,
    damage: tuple[DamageDice, ...],
    save_ability: str,
    range_band: str,
    *,
    slot_level: int | None,
    slot_available: int | None = None,
    on_success: str = "half",
    innate_sorcery: bool = False,
    preparation_time: str = "none",
    extra_notes: tuple[str, ...] = (),
    extra_failure_points: tuple[str, ...] = (),
) -> DamageRoutine:
    _, _, target_count = reference_for(level, category)
    dc = 8 + _pb(level) + _ability_mod(level) + int(innate_sorcery)
    sorcerer = class_name == "Sorcerer"
    if sorcerer and preparation_time == "none":
        preparation_time = (
            f"{spell_name} must already be on the Sorcerer's prepared-spell list; "
            "a Sorcerer can replace only one prepared spell when gaining a Sorcerer level; no precombat action"
        )
    ledger_resources: list[ResourceUse] = []
    resource_labels: list[str] = []
    if innate_sorcery:
        ledger_resources.append(_resource("Innate Sorcery", "long_rest", available=2, timing="setup"))
        resource_labels.append("1 Innate Sorcery use")
    if slot_level is not None:
        if slot_available is None:
            raise ValueError("slot_available is required for a slotted spell")
        ledger_resources.append(
            _resource(
                f"Level-{slot_level} spell slot",
                "long_rest",
                available=slot_available,
                kind="spell_slot",
                pool=f"Level-{slot_level} spell slots",
            )
        )
        resource_labels.append(f"1 level-{slot_level} spell slot")
    slot_suffix = f"{slot_level}" if slot_level is not None else "Cantrip"
    window_suffix = "Cold Start" if slot_level is not None else "Sustained"
    return DamageRoutine(
        name=f"{class_name} {level} {'Innate Sorcery ' if innate_sorcery else ''}{spell_name} {slot_suffix} {window_suffix}",
        burst_window="cold_start" if slot_level is not None else "sustained",
        recovery="long_rest" if slot_level is not None or innate_sorcery else "at_will",
        range_band=range_band,
        setup="Innate Sorcery bonus action on the damage turn" if innate_sorcery else "none",
        save_events=(
            SaveEvent(
                name=f"{spell_name} {slot_suffix}",
                count=1,
                save_dc=dc,
                save_bonus=_save_bonus(level, category, save_ability),
                save_ability=save_ability,
                damage=damage,
                on_success=on_success,
                target_count=target_count,
            ),
        ),
        category=category,
        level=level,
        resources=tuple(resource_labels),
        notes=(
            f"The category reference credits {target_count} meaningful targets, not the spell's geometric maximum.",
            *(
                (
                    f"{spell_name} must already be on the Sorcerer's level-up-locked prepared-spell list; this is not a daily list rebuild.",
                    "No Metamagic option or Sorcery Point is used; the Bonus Action is spent only on Innate Sorcery.",
                    *(
                        ("The ledger pays one direct Innate Sorcery use rather than the level-7 Sorcery Incarnate 2-SP fallback.",)
                        if level >= 7
                        else ()
                    ),
                    *(
                        (f"Sorcerous Restoration can restore up to {level // 2} spent Sorcery Points after one Short Rest per Long Rest, but it does not restore the direct Innate use or the spell slot.",)
                        if level >= 5
                        else ()
                    ),
                )
                if sorcerer and innate_sorcery
                else ()
            ),
            *extra_notes,
        ),
        option_name=class_name,
        execution=_execution(
            (
                _round(
                    1,
                    actions=(f"Cast {spell_name}{f' with a level-{slot_level} slot' if slot_level is not None else ''}",),
                    action_types=("magic",),
                    bonus_actions=("Activate Innate Sorcery",) if innate_sorcery else (),
                ),
            ),
            preparation_time=preparation_time,
            resources=tuple(ledger_resources),
            target_access=f"the stated area can include {target_count} meaningful targets without including protected allies",
            failure_points=(
                "one or more targets succeed on the save",
                "targets are too dispersed for the reference target count",
                "damage resistance or immunity applies",
                *(('required spell slot is unavailable',) if slot_level is not None else ()),
                *extra_failure_points,
            ),
        ),
    )


def _sorcerer_cacophonic_shield(level: int) -> DamageRoutine:
    """FRHoF close-area pressure; movement supplies one clean trigger per target per turn."""

    category: DprCategory = "close_aoe"
    slot_level, available = _top_full_caster_slot(level)
    if slot_level < 3:
        raise ValueError("Cacophonic Shield requires a level-3 or higher spell slot")
    _, _, target_count = reference_for(level, category)
    save_events = tuple(
        SaveEvent(
            name=f"Cacophonic Shield (噪鸣护盾) entry trigger R{number}",
            count=1,
            save_dc=8 + _pb(level) + _ability_mod(level) + 1,
            save_bonus=_save_bonus(level, category, "con"),
            save_ability="con",
            damage=(_dice(slot_level, 6, "Cacophonic Shield thunder"),),
            on_success="half",
            target_count=target_count,
            round_number=number,
        )
        for number in range(1, 4)
    )
    rounds = (
        _round(
            1,
            actions=(f"Cast Cacophonic Shield (噪鸣护盾) with a level-{slot_level} slot",),
            action_types=("magic",),
            bonus_actions=("Activate Innate Sorcery",),
            movement="after casting, move so the 10-foot emanation enters two visible enemies' spaces",
        ),
        *tuple(
            _round(
                number,
                actions=("Dodge",),
                action_types=("other",),
                movement="move the 10-foot emanation fully out of the same two enemies' spaces and back into them once",
            )
            for number in (2, 3)
        ),
    )
    return DamageRoutine(
        name=f"Sorcerer {level} Innate Sorcery Cacophonic Shield (噪鸣护盾) {slot_level} Three-Round Close AoE",
        burst_window="sustained",
        recovery="long_rest",
        range_band="close self 10-ft emanation",
        setup="round 1 action casts, Bonus Action activates Innate Sorcery, and movement supplies the first entry trigger",
        save_events=save_events,
        category=category,
        level=level,
        resources=("1 Innate Sorcery use", f"1 level-{slot_level} spell slot", "Concentration for three rounds"),
        notes=(
            "Exactly one save per creature per turn is counted. Entry plus end-of-turn is never double-counted against the same creature on the same turn.",
            "Rounds 2-3 use Dodge and spend movement to leave and re-enter; they do not add a cantrip or assume enemies voluntarily end turns inside the emanation.",
            f"The close-AoE reference credits {target_count} visible clustered enemies, not every creature the emanation might touch.",
            "Chosen allies are immune to the spell, but enemy clustering, sight, and movement geometry remain real access requirements.",
            "Innate Sorcery raises the spell save DC by 1 for the entire three-round window.",
            "Cacophonic Shield must already be on the Sorcerer's level-up-locked prepared-spell list; no precombat casting is assumed.",
            "No Metamagic option, Sorcery Point, Circle Magic, or second trigger is credited.",
            "This is close-area spell pressure, not a melee-weapon route and not evidence for the Sorcerer's weapon-role rank.",
            *(
                ("The ledger pays one direct Innate Sorcery use rather than the level-7 Sorcery Incarnate 2-SP fallback.",)
                if level >= 7
                else ()
            ),
            *(
                (f"Sorcerous Restoration can restore up to {level // 2} spent Sorcery Points after one Short Rest per Long Rest, but it restores neither the direct Innate use nor the spell slot.",)
                if level >= 5
                else ()
            ),
        ),
        option_name="Sorcerer",
        execution=_execution(
            rounds,
            damage_rounds=3,
            preparation_time=(
                "Cacophonic Shield (噪鸣护盾) must already be on the Sorcerer's prepared-spell list; "
                "a Sorcerer can replace only one prepared spell when gaining a Sorcerer level; no precombat action"
            ),
            duration="Cacophonic Shield lasts up to 10 minutes with Concentration; Innate Sorcery covers the scored three rounds",
            concentration=True,
            resources=(
                _resource("Innate Sorcery", "long_rest", available=2, timing="setup"),
                _resource(
                    f"Level-{slot_level} spell slot",
                    "long_rest",
                    available=available,
                    timing="setup",
                    kind="spell_slot",
                    pool=f"Level-{slot_level} spell slots",
                ),
            ),
            target_access=(
                f"{target_count} visible clustered enemies can fit inside the 10-foot emanation, and the caster can move it "
                "fully out of and back into both spaces within one turn on rounds 2-3"
            ),
            failure_points=(
                "Concentration is broken",
                "the enemies spread out, become unseen, or block the caster's movement",
                "the caster lacks enough movement to leave and re-enter both spaces",
                "one or more enemies succeed on the Constitution save",
                "thunder resistance or immunity applies",
                "the caster cannot safely approach or opportunity attacks punish the movement loop",
                "the required spell slot or direct Innate Sorcery use is unavailable",
            ),
        ),
    )


def _sorcerer_close_aoe(level: int) -> DamageRoutine:
    if level == 4:
        return _instant_save_spell(
            "Sorcerer",
            "Thunderwave",
            level,
            "close_aoe",
            (_dice(3, 8, "Thunderwave"),),
            "con",
            "close 15-ft cube originating from the caster",
            slot_level=2,
            slot_available=3,
            innate_sorcery=True,
            extra_notes=(
                "A level-2 slot raises Thunderwave from 2d8 to 3d8.",
                "This is close-area spell pressure, not a melee-weapon route.",
            ),
        )
    return _sorcerer_cacophonic_shield(level)


def _persistent_emanation(
    class_name: str,
    spell_name: str,
    level: int,
    slot_level: int,
    damage_dice: int,
    save_ability: str,
    radius: int,
    slot_available: int,
) -> DamageRoutine:
    category: DprCategory = "close_aoe"
    grants_bonus_disengage = spell_name == "Conjure Woodland Beings"
    _, _, target_count = reference_for(level, category)
    save_events = tuple(
        SaveEvent(
            name=f"{spell_name} once-per-turn trigger R{number}",
            count=1,
            save_dc=8 + _pb(level) + _ability_mod(level),
            save_bonus=_save_bonus(level, category, save_ability),
            save_ability=save_ability,
            damage=(_dice(damage_dice, 8, spell_name),),
            on_success="half",
            target_count=target_count,
            round_number=number,
        )
        for number in range(1, 4)
    )
    rounds = (
        _round(
            1,
            actions=(f"Cast {spell_name} with a level-{slot_level} slot",),
            action_types=("magic",),
            bonus_actions=("Use the spell's Disengage option",) if grants_bonus_disengage else (),
            movement=f"move so the {radius}-foot emanation enters two enemies' spaces",
        ),
        _round(
            2,
            actions=("Dodge",),
            action_types=("other",),
            bonus_actions=("Use the spell's Disengage option",) if grants_bonus_disengage else (),
            movement=f"reposition so the {radius}-foot emanation enters the same two enemies' spaces",
        ),
        _round(
            3,
            actions=("Dodge",),
            action_types=("other",),
            bonus_actions=("Use the spell's Disengage option",) if grants_bonus_disengage else (),
            movement=f"reposition so the {radius}-foot emanation enters the same two enemies' spaces",
        ),
    )
    return DamageRoutine(
        name=f"{class_name} {level} {spell_name} {slot_level} Three-Round Close AoE",
        burst_window="sustained",
        recovery="long_rest",
        range_band=f"close {radius}-ft emanation",
        setup="round 1 action casts the spell; movement supplies the first legal entry trigger",
        save_events=save_events,
        category=category,
        level=level,
        resources=(f"1 level-{slot_level} spell slot", "Concentration for three rounds"),
        notes=(
            "Exactly one save per creature per turn is counted; no entry-plus-end-turn double dip is modeled.",
            "Rounds 2-3 use Dodge rather than adding single-target cantrip damage to the AoE score.",
            f"The close-AoE reference credits {target_count} targets throughout the three-round horizon.",
            f"{spell_name} must be selected during the preceding Long Rest as one of the {class_name}'s prepared spells.",
        ),
        option_name=class_name,
        execution=_execution(
            rounds,
            damage_rounds=3,
            preparation_time=f"selected during the preceding Long Rest as one of the {class_name}'s prepared spells",
            duration=f"{spell_name} lasts up to 10 minutes with Concentration",
            concentration=True,
            resources=(
                _resource(
                    f"Level-{slot_level} spell slot",
                    "long_rest",
                    available=slot_available,
                    timing="setup",
                    kind="spell_slot",
                    pool=f"Level-{slot_level} spell slots",
                ),
            ),
            target_access=f"the caster can move the {radius}-foot emanation fully away from and then back into {target_count} enemies on later rounds when scoring the same targets",
            failure_points=(
                "Concentration is broken",
                "enemies spread out or block the caster's movement",
                "the caster lacks enough movement to take the emanation out of the same targets' spaces and re-enter them",
                "one or more enemies succeed on the save",
                "the caster cannot safely approach the targets",
                *(("the caster cannot see a target for the spell's trigger",) if grants_bonus_disengage else ()),
            ),
        ),
    )


def _conjure_animals_three_round() -> DamageRoutine:
    class_name = "Druid"
    level = 5
    category: DprCategory = "ranged_aoe"
    _, _, target_count = reference_for(level, category)
    save_events = tuple(
        SaveEvent(
            name=f"Conjure Animals once-per-turn trigger R{number}",
            count=1,
            save_dc=8 + _pb(level) + _ability_mod(level),
            save_bonus=_save_bonus(level, category, "dex"),
            save_ability="dex",
            damage=(_dice(3, 10, "Conjure Animals"),),
            on_success="none",
            target_count=target_count,
            round_number=number,
        )
        for number in range(1, 4)
    )
    rounds = (
        _round(
            1,
            actions=("Cast Conjure Animals with a level-3 slot",),
            action_types=("magic",),
            movement="after casting, move at least 5 feet and move the spectral pack up to 30 feet through three targets",
            notes=("The pack's appearance alone does not trigger damage; its post-cast movement does.",),
        ),
        _round(
            2,
            actions=("Dodge",),
            action_types=("other",),
            movement="move on the Druid's turn and move the spectral pack up to 30 feet through three targets",
        ),
        _round(
            3,
            actions=("Dodge",),
            action_types=("other",),
            movement="move on the Druid's turn and move the spectral pack up to 30 feet through three targets",
        ),
    )
    return DamageRoutine(
        name="Druid 5 Conjure Animals 3 Three-Round Ranged AoE",
        burst_window="sustained",
        recovery="long_rest",
        range_band="ranged 60-ft placement; pack movement 30 ft; 10-ft trigger distance",
        setup="round 1 action casts; remaining movement moves the pack and supplies the first trigger",
        save_events=save_events,
        category=category,
        level=level,
        resources=("1 level-3 spell slot", "Concentration for three rounds"),
        notes=(
            "Each creature makes at most one save per turn.",
            "Only the own-turn movement trigger is scored; possible target-end-turn second triggers are excluded.",
            "On later turns, reusing the same targets requires the pack to move more than 10 feet away and then back within 10 feet, or requires those targets to have moved away first.",
            "The ranged-AoE reference credits three clustered targets, not every creature the pack might reach.",
            "Conjure Animals must be selected during the preceding Long Rest as one of the Druid's prepared spells.",
        ),
        option_name=class_name,
        execution=_execution(
            rounds,
            damage_rounds=3,
            preparation_time="selected during the preceding Long Rest as one of the Druid's prepared spells",
            duration="Conjure Animals lasts up to 10 minutes with Concentration",
            concentration=True,
            resources=(
                _resource(
                    "Level-3 spell slot",
                    "long_rest",
                    available=2,
                    timing="setup",
                    kind="spell_slot",
                    pool="Level-3 spell slots",
                ),
            ),
            target_access="three clustered targets are reachable by the 60-foot placement plus 30-foot pack movement, and the pack can withdraw beyond 10 feet and return within 30 feet on later turns",
            failure_points=(
                "Concentration is broken",
                "the Druid has no remaining movement or the pack lacks a legal post-cast path on round 1",
                "the pack lacks enough movement to leave and re-enter the same targets' 10-foot trigger distance",
                "targets spread farther than the pack can traverse",
                "targets succeed on Dexterity saves and take no damage",
            ),
        ),
    )


def _close_aoe_peers(level: int) -> tuple[DamageRoutine, DamageRoutine]:
    if level == 4:
        return (
            _instant_save_spell(
                "Cleric",
                "Word of Radiance",
                level,
                "close_aoe",
                (_dice(1, 6, "Word of Radiance"),),
                "con",
                "close 5-ft emanation",
                slot_level=None,
                on_success="none",
                extra_notes=(
                    "The cantrip deals no damage on a successful Constitution save.",
                    "Word of Radiance must be selected as one of the Cleric's known cantrips.",
                ),
            ),
            _instant_save_spell(
                "Druid",
                "Thunderwave",
                level,
                "close_aoe",
                (_dice(3, 8, "Thunderwave"),),
                "con",
                "close 15-ft cube originating from the caster",
                slot_level=2,
                slot_available=3,
                preparation_time="selected during the preceding Long Rest as one of the Druid's prepared spells",
                extra_notes=("A level-2 slot raises Thunderwave from 2d8 to 3d8.",),
            ),
        )
    if level == 5:
        return (
            _persistent_emanation("Cleric", "Spirit Guardians", level, 3, 3, "wis", 15, 2),
            _instant_save_spell(
                "Druid",
                "Thunderwave",
                level,
                "close_aoe",
                (_dice(4, 8, "Thunderwave"),),
                "con",
                "close 15-ft cube originating from the caster",
                slot_level=3,
                slot_available=2,
                preparation_time="selected during the preceding Long Rest as one of the Druid's prepared spells",
                extra_notes=("A level-3 slot raises Thunderwave from 2d8 to 4d8.",),
            ),
        )
    if level == 11:
        return (
            _persistent_emanation("Cleric", "Spirit Guardians", level, 6, 6, "wis", 15, 1),
            _persistent_emanation("Druid", "Conjure Woodland Beings", level, 6, 7, "wis", 10, 1),
        )
    if level == 17:
        return (
            _persistent_emanation("Cleric", "Spirit Guardians", level, 9, 9, "wis", 15, 1),
            _persistent_emanation("Druid", "Conjure Woodland Beings", level, 9, 10, "wis", 10, 1),
        )
    raise ValueError(f"unsupported close-AoE calibration level {level}")


def _ranged_aoe_peers(level: int) -> tuple[DamageRoutine, DamageRoutine]:
    if level == 4:
        return (
            _instant_save_spell(
                "Bard",
                "Shatter",
                level,
                "ranged_aoe",
                (_dice(3, 8, "Shatter"),),
                "con",
                "ranged 60-ft point, 10-ft-radius sphere",
                slot_level=2,
                slot_available=3,
            ),
            _instant_save_spell(
                "Sorcerer",
                "Shatter",
                level,
                "ranged_aoe",
                (_dice(3, 8, "Shatter"),),
                "con",
                "ranged 60-ft point, 10-ft-radius sphere",
                slot_level=2,
                slot_available=3,
                innate_sorcery=True,
                extra_notes=("Innate Sorcery raises the Sorcerer spell save DC by 1 for 1 minute.",),
            ),
        )
    if level == 5:
        return (
            _conjure_animals_three_round(),
            _instant_save_spell(
                "Wizard",
                "Fireball",
                level,
                "ranged_aoe",
                (_dice(8, 6, "Fireball"),),
                "dex",
                "ranged 150-ft point, 20-ft-radius sphere",
                slot_level=3,
                slot_available=2,
                extra_notes=(
                    "Fireball must be in the Wizard's spellbook and prepared; no combat-round setup action is required.",
                    "Once per Long Rest, Arcane Recovery can restore one expended level-3 slot after a Short Rest at level 5.",
                ),
            ),
        )
    if level == 11:
        return (
            _instant_save_spell(
                "Cleric",
                "Flame Strike",
                level,
                "ranged_aoe",
                (_dice(6, 6, "Flame Strike fire"), _dice(6, 6, "Flame Strike radiant")),
                "dex",
                "ranged 60-ft point, 10-ft-radius cylinder",
                slot_level=6,
                slot_available=1,
                preparation_time="selected during the preceding Long Rest as one of the Cleric's prepared spells",
                extra_notes=("Upcasting to level 6 raises both the Fire and Radiant portions from 5d6 to 6d6.",),
            ),
            _instant_save_spell(
                "Sorcerer",
                "Chain Lightning",
                level,
                "ranged_aoe",
                (_dice(10, 8, "Chain Lightning"),),
                "dex",
                "ranged 150 ft; secondary targets within 30 ft of the first",
                slot_level=6,
                slot_available=1,
                innate_sorcery=True,
                extra_notes=(
                    "Innate Sorcery raises the Sorcerer spell save DC by 1.",
                    "The spell can reach four creatures, but the category reference credits three meaningful targets.",
                ),
            ),
        )
    if level == 17:
        return (
            _instant_save_spell(
                "Ranger",
                "Conjure Volley",
                level,
                "ranged_aoe",
                (_dice(8, 8, "Conjure Volley"),),
                "dex",
                "ranged 150-ft point, 40-ft-radius cylinder",
                slot_level=5,
                slot_available=1,
                preparation_time="must already be on the Ranger's prepared-spell list; after a Long Rest, the Ranger can replace only one prepared spell with another Ranger spell",
                extra_notes=(
                    "Conjure Volley must already be prepared; the 2024 Ranger does not rebuild its whole prepared list each day and can replace only one spell whenever it finishes a Long Rest.",
                    "The required melee or ranged weapon worth at least 1 CP is brandished, not expended; ammunition alone is not the component.",
                    "This Wisdom-20 spell-DC branch is separate from the Great Weapon Master longbow stat branch and is not double-counted with it.",
                ),
            ),
            _instant_save_spell(
                "Wizard",
                "Meteor Swarm",
                level,
                "ranged_aoe",
                (_dice(20, 6, "Meteor Swarm fire"), _dice(20, 6, "Meteor Swarm bludgeoning")),
                "dex",
                "ranged 1 mile; four 40-ft-radius spheres",
                slot_level=9,
                slot_available=1,
                extra_notes=(
                    "A creature in overlapping spheres is damaged only once.",
                    "The category reference credits three meaningful targets despite the spell's much larger geometric ceiling.",
                    "Meteor Swarm must be in the Wizard's spellbook and prepared.",
                ),
                extra_failure_points=("one or more chosen impact points within 1 mile are not visible",),
            ),
        )
    raise ValueError(f"unsupported ranged-AoE calibration level {level}")


def _sustained_peers(level: int) -> tuple[DamageRoutine, ...]:
    """One legal optimized ranged-sustained anchor for every official base class."""

    return (
        _artificer_fire_bolt(level),
        _barbarian_javelin(level),
        _bard_true_strike(level),
        _cleric_true_strike_crossbow(level),
        _druid_true_strike_crossbow(level),
        _fighter_longbow(level),
        _monk_thrown_dagger(level),
        _paladin_divine_favor(level),
        _ranger_hunters_mark(level),
        _rogue_shortbow(level),
        _sorcerer_innate_fire_bolt(level),
        _warlock_agonizing_eldritch_blast(level),
        _wizard_fire_bolt(level),
    )


def _ranged_burst_peers(level: int) -> tuple[DamageRoutine, ...]:
    return (
        _fighter_longbow(level, action_surge=True),
        _scorching_ray_burst("Wizard", level),
        _scorching_ray_burst("Sorcerer", level),
        _sorcerer_spellfire_flare(level),
    )


def base_class_routines() -> tuple[DamageRoutine, ...]:
    """Return the default base-class calibration inventory.

    The four critical levels each contain all thirteen ranged-sustained class
    anchors, four same-level ranged-burst peers, and at least two peers in each
    AoE category. Each level also has Monk close routes plus Paladin greatsword,
    exact Vex/Nick at-will and Divine Favor routes, and a cold-start Divine
    Smite burst. Ranger has an exact three-round Hunter's Mark/Vex/Nick/Dual
    Wielder close route at each sampled level. Rogue has an exact heterogeneous
    Vex/Nick/Dual-Wielder close route with first-hit Sneak Attack at each sampled
    level. Sorcerer has explicit Spellfire Flare, close-AoE, Shadow Blade (幽影刃), and
    Quickened True Strike routes; levels 11 and 17 also expose Tasha's
    Otherworldly Guise action economy, and a level-20 endpoint exposes Arcane
    Apotheosis without pretending it exists at level 17. The level-10 Artificer
    gem row separately exposes its actual cold-start action and daily item allocation.
    Warlock rows separate at-will and Hex Eldritch Blast, Agonizing True Strike,
    at-will/Hex/Spirit-Shroud Pact Blade, exact first-hit Eldritch-Smite Prone
    sequencing, the level-12 Devouring Blade breakpoint, and a peak-only
    level-17 Foresight prestart comparator.
    Wizard has separate at-will True Strike, cold-start Shadow Blade, a level-7
    self-Polymorph Giant Ape setup-amortized route, Tasha's Otherworldly Guise,
    and three-round CME/Scorching-Ray slot-accounting rows; its Shapechange
    dragon line is retained only as an excluded condition ceiling.
    """

    routines: list[DamageRoutine] = []
    for level in CALIBRATION_LEVELS:
        routines.extend(_sustained_peers(level))
        routines.extend(_ranged_burst_peers(level))
        routines.extend(_close_aoe_peers(level))
        routines.append(_sorcerer_close_aoe(level))
        routines.extend(_ranged_aoe_peers(level))
        routines.append(_monk_unarmed(level))
        routines.append(_monk_unarmed(level, flurry=True))
        routines.append(_paladin_greatsword_divine_favor(level))
        routines.append(_paladin_vex_nick(level, divine_favor=False))
        routines.append(_paladin_vex_nick(level, divine_favor=True))
        routines.append(_paladin_divine_smite_burst(level))
        routines.append(_ranger_vex_nick_hunters_mark(level))
        routines.append(_rogue_vex_nick_dual_wielder(level))
        routines.append(_sorcerer_shadow_blade(level))
        routines.append(_sorcerer_quickened_true_strike(level, ranged=False))
        routines.append(_sorcerer_quickened_true_strike(level, ranged=True))
        routines.append(_wizard_true_strike(level))
        routines.append(_wizard_shadow_blade(level))
        routines.append(_warlock_hex_eldritch_blast(level))
        routines.append(_warlock_agonizing_true_strike(level))
        routines.append(_warlock_gwm_pact_blade(level))
        routines.append(
            _warlock_gwm_pact_blade(
                level,
                rider="hex" if level == 4 else "spirit_shroud",
            )
        )
        if level >= 5:
            routines.append(_warlock_spirit_shroud_eldritch_smite_dump(level))
        if level == 5:
            routines.append(_warlock_gwm_pact_blade(level, rider="hex"))
            routines.append(_warlock_hex_eldritch_smite_dump_5())
        if level >= 11:
            routines.append(_sorcerer_otherworldly_guise(level, ranged=False))
            routines.append(_sorcerer_otherworldly_guise(level, ranged=True))
            routines.append(_wizard_otherworldly_guise(level))
            routines.append(_wizard_cme_scorching_ray_slot_dump(level))
        if level == 17:
            routines.append(_sorcerer_blade_of_disaster())
            routines.append(_warlock_foresight_spirit_shroud())
    routines.append(_warlock_gwm_pact_blade(12))
    routines.append(_warlock_gwm_pact_blade(12, rider="spirit_shroud"))
    routines.append(_warlock_spirit_shroud_eldritch_smite_dump(12))
    routines.append(_artificer_elemental_gem_cold_start())
    routines.append(_wizard_polymorph_giant_ape())
    routines.append(_druid_shapechange_adult_gold_dragon())
    routines.append(_wizard_shapechange_adult_gold_dragon())
    routines.append(_sorcerer_arcane_apotheosis_true_strike())
    return tuple(routines)
