from __future__ import annotations

from dataclasses import replace
from functools import wraps

from .base_class_benchmarks import base_class_routines
from .core.model import (
    ActionRound,
    AttackEvent,
    ConditionalDamageEvent,
    DamageDice,
    DamageRoutine,
    ExecutionLedger,
    FirstHitRiderEvent,
    HitPoolDamageEvent,
    MissAdvantageSequenceEvent,
    MissRerollEvent,
    ResourceUse,
    SaveEvent,
    VexChainEvent,
    VexSequenceEvent,
    VexSequenceRound,
)


def _dice(count: int, sides: int, label: str = "", crit_doubles: bool = True) -> DamageDice:
    return DamageDice(count, sides, crit_doubles=crit_doubles, label=label)


def _gwf(count: int, sides: int, label: str = "", crit_doubles: bool = True) -> DamageDice:
    return DamageDice(count, sides, crit_doubles=crit_doubles, label=label, minimum_roll=3)


def _round(
    phase: str,
    number: int,
    *,
    actions: tuple[str, ...] = (),
    action_types: tuple[str, ...] = (),
    bonus_actions: tuple[str, ...] = (),
    reactions: tuple[str, ...] = (),
    extra_action_sources: tuple[str, ...] = (),
    extra_action_allowed_types: tuple[tuple[str, ...], ...] = (),
    movement: str = "",
    notes: tuple[str, ...] = (),
) -> ActionRound:
    return ActionRound(
        phase=phase,
        round_number=number,
        actions=actions,
        action_types=action_types,
        bonus_actions=bonus_actions,
        reactions=reactions,
        extra_action_sources=extra_action_sources,
        extra_action_allowed_types=extra_action_allowed_types,
        movement=movement,
        notes=notes,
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
    *,
    rounds: tuple[ActionRound, ...],
    combat_setup_rounds: int = 0,
    damage_rounds: int = 1,
    preparation_time: str = "none",
    duration: str = "instantaneous",
    concentration: bool = False,
    resource_uses: tuple[ResourceUse, ...] = (),
    target_access: str,
    failure_points: tuple[str, ...],
) -> ExecutionLedger:
    return ExecutionLedger(
        rounds=rounds,
        precombat_setup_rounds=len({r.round_number for r in rounds if r.phase == "precombat"}),
        combat_setup_rounds=combat_setup_rounds,
        damage_rounds=damage_rounds,
        preparation_time=preparation_time,
        duration=duration,
        concentration=concentration,
        resource_uses=resource_uses,
        target_access=target_access,
        failure_points=failure_points,
    )


def _valor_dual_execution(bonus_action: str, *, condition_note: str = "") -> ExecutionLedger:
    failure_points = ["concentration loss", "target outside 5 feet", "attack misses", "precombat setup unavailable"]
    if condition_note:
        failure_points.append(condition_note)
    return _execution(
        rounds=(
            _round("precombat", -1, actions=("Cast CME8",), action_types=("magic",)),
            _round(
                "combat",
                1,
                actions=("Cast Scorching Ray7", "Valor Attack action: Eldritch Blast replacement plus two scimitar attacks (one Nick)"),
                action_types=("magic", "attack"),
                bonus_actions=(bonus_action,),
                extra_action_sources=("Action Surge",),
                extra_action_allowed_types=(("attack", "other"),),
            ),
        ),
        preparation_time="1 action immediately before combat; CME lasts up to 10 minutes",
        duration="CME up to 10 minutes; burst measured for one turret turn",
        concentration=True,
        resource_uses=(
            _resource("8th-level spell slot", "long_rest", timing="preparation", kind="spell_slot", phase="precombat", round_number=-1),
            _resource("7th-level spell slot", "long_rest", kind="spell_slot"),
            _resource("Action Surge", "short_rest"),
        ),
        target_access="all spell and weapon attacks require the target within 5 feet and Spell Sniper for adjacent ranged spell attacks",
        failure_points=tuple(failure_points),
    )


def _external_condition_execution(ledger: ExecutionLedger, condition: str) -> ExecutionLedger:
    return replace(
        ledger,
        target_access=f"{ledger.target_access}; target is already {condition} from an external source",
        failure_points=ledger.failure_points + (f"external {condition} setup is not costed to this routine",),
    )


def _models_fighter_studied_attacks(builder):
    """Attach the generic same-target miss-Advantage sequence to a Fighter row."""

    @wraps(builder)
    def wrapped(*args, **kwargs):
        routine = builder(*args, **kwargs)
        note = (
            "Studied Attacks is modeled in declared attack order against one continuing target: a final miss grants Advantage to the next attack before the end of the Fighter's next turn; no pre-existing state is assumed."
        )
        return replace(
            routine,
            miss_advantage_sequence_events=(
                MissAdvantageSequenceEvent(
                    name="Fighter 13+ Studied Attacks",
                    trigger_event_names=tuple(event.name for event in routine.events),
                ),
            ),
            notes=routine.notes + (() if note in routine.notes else (note,)),
        )

    return wrapped


def _fighter_surge_execution(
    *,
    precombat_action: str = "",
    precombat_action_type: str = "magic",
    bonus_action: str = "Polearm Master attack",
    concentration: bool = False,
    duration: str = "one burst turn",
    resource_uses: tuple[ResourceUse, ...] = (),
    target_access: str = "the greatsword sequence requires a target within 5 feet",
    failure_points: tuple[str, ...] = ("attack misses", "target access or weapon switching fails"),
) -> ExecutionLedger:
    rounds: list[ActionRound] = []
    if precombat_action:
        rounds.append(_round("precombat", -1, actions=(precombat_action,), action_types=(precombat_action_type,)))
    rounds.append(
        _round(
            "combat",
            1,
            actions=("Attack action", "Attack action"),
            action_types=("attack", "attack"),
            bonus_actions=(bonus_action,),
            extra_action_sources=("Action Surge",),
            extra_action_allowed_types=(("attack", "other"),),
        )
    )
    return _execution(
        rounds=tuple(rounds),
        preparation_time="1 action immediately before combat" if precombat_action else "none",
        duration=duration,
        concentration=concentration,
        resource_uses=(_resource("Action Surge", "short_rest", available=2),) + resource_uses,
        target_access=target_access,
        failure_points=failure_points,
    )


def _fighter_cme4_item_execution(bonus_action: str) -> ExecutionLedger:
    return _fighter_surge_execution(
        precombat_action="Use a specific Enspelled Weapon (Level 4) charge to cast CME4",
        bonus_action=bonus_action,
        concentration=True,
        duration="CME up to 10 minutes; one charge can support later turns while concentration lasts",
        resource_uses=(
            _resource(
                "Enspelled Weapon charge",
                "dawn",
                available=6,
                timing="preparation",
                kind="charge",
                phase="precombat",
                round_number=-1,
            ),
        ),
        failure_points=(
            "specific very-rare Enspelled Weapon is unavailable",
            "concentration loss",
            "target outside 5 feet",
            "attack misses",
            "precombat setup unavailable",
        ),
    )


def all_routines() -> dict[str, DamageRoutine]:
    routines = [
        wizard_cme_scorching_ray_20(),
        valor_bard_warlock_fighter_turret_longbow_20(),
        valor_bard_warlock_fighter_turret_shortbow_20(),
        valor_bard_warlock_fighter_turret_shortbow_prior_vex_20(),
        valor_bard_warlock_fighter_turret_dual_scimitar_20(),
        valor_bard_warlock_fighter_turret_vorpal_dual_scimitar_20(),
        valor_bard_warlock_fighter_turret_bracers_dual_scimitar_20(),
        valor_bard_warlock_fighter_turret_bracers_vorpal_dual_scimitar_20(),
        valor_bard_warlock_fighter_turret_bracers_vorpal_dual_scimitar_paralyzed_20(),
        champion_polearm_gwf_20(),
        battle_master_polearm_gwf_20(),
        eldritch_knight_polearm_gwf_cme_true_strike_20(),
        fighter_vorpal_polearm_cme4_20(),
        fighter_vorpal_polearm_cme4_paralyzed_20(),
        champion_vorpal_polearm_cme4_20(),
        champion_vorpal_polearm_cme4_paralyzed_20(),
        eldritch_knight_vorpal_cme4_bracers_booming_blade_20(),
        eldritch_knight_vorpal_cme4_bracers_booming_blade_paralyzed_20(),
        vengeance_paladin_dual_wield_20(),
        noble_genies_paladin_cme_20(),
        paladin_gwm_searing_smite_20(),
        berserker_gwm_20(),
        hunter_ranger_dual_wield_20(),
        warlock_eldritch_blast_hex_20(),
        warlock_eldritch_blast_hex_bracers_20(),
        light_cleric_fireball_9(),
        druid_conjure_woodland_beings_13(),
        wizard_cme_scorching_ray_cold_start_20(),
        valor_bard_longbow_cold_start_20(),
        valor_bard_shortbow_cold_start_20(),
        valor_bard_dual_scimitar_cold_start_20(),
        eldritch_knight_cme_true_strike_cold_start_20(),
        vengeance_paladin_dual_wield_cold_start_20(),
        noble_genies_paladin_cme_cold_start_20(),
        paladin_gwm_searing_smite_cold_start_20(),
        hunter_ranger_dual_wield_cold_start_20(),
    ]
    routines.extend(base_class_routines())
    return {routine_id(routine): routine for routine in routines}


def routine_id(routine: DamageRoutine) -> str:
    return (
        routine.name.lower()
        .replace(" ", "-")
        .replace("/", "-")
        .replace("：", "-")
        .replace("，", "")
        .replace("+", "plus")
    )


def wizard_cme_scorching_ray_20() -> DamageRoutine:
    return DamageRoutine(
        name="Wizard 20 CME9 + Scorching Ray8",
        level=20,
        category="close_burst",
        events=(
            AttackEvent(
                name="8th-level Scorching Ray, 9 rays, 2d6 + 7d8",
                count=9,
                attack_bonus=11,
                target_ac=23,
                damage=(_dice(2, 6, "Scorching Ray"), _dice(7, 8, "CME9")),
            ),
        ),
        burst_window="prebuffed",
        recovery="long_rest",
        range_band="close 15-foot emanation",
        setup="CME is already active; the burst spends an 8th-level slot.",
        resources=("9th-level slot: CME", "8th-level slot: Scorching Ray", "concentration"),
        notes=(
            "All-hit ceiling anchor is 346.5 before hit chance.",
            "Both CME and Scorching Ray must be in the Wizard's spellbook and prepared.",
            "This prestarted row is a peak-only comparator. The cold-start companion pays CME's Magic action inside initiative and is the primary calibration row.",
            "The 9th- and 8th-level slots are separate daily resources; neither can be restored by Arcane Recovery.",
        ),
        option_name="Wizard",
        calibration_role="peak_only",
        execution=_execution(
            rounds=(
                _round("precombat", -1, actions=("Cast CME9",), action_types=("magic",)),
                _round("combat", 1, actions=("Cast Scorching Ray8",), action_types=("magic",)),
            ),
            preparation_time="CME and Scorching Ray recorded in the spellbook and prepared after a Long Rest; one CME Magic action taken at any legal point within the preceding 10 minutes",
            duration="CME up to 10 minutes; burst measured for one Scorching Ray turn",
            concentration=True,
            resource_uses=(
                _resource("9th-level spell slot", "long_rest", available=1, timing="preparation", kind="spell_slot", phase="precombat", round_number=-1, pool="9th-level spell slots"),
                _resource("8th-level spell slot", "long_rest", available=1, kind="spell_slot", pool="8th-level spell slots"),
            ),
            target_access="all nine rays require the target to remain within the 15-foot CME emanation",
            failure_points=(
                "CME is Counterspelled, Dispelled, suppressed, or loses Concentration before the ray turn",
                "the target remains outside the 15-foot Emanation or forces the Wizard away",
                "one or more of the nine separate ray attacks miss",
                "the encounter begins without a legal precombat Magic action inside CME's 10-minute duration",
                "the unique level-9 or level-8 slot is unavailable or reserved for another caster function",
                "Fire resistance or immunity applies to Scorching Ray and the chosen CME damage type is resisted or immune",
            ),
        ),
    )


def _valor_bard_turret_events(extra_attack: AttackEvent) -> tuple[AttackEvent, ...]:
    return (
        AttackEvent(
            name="7th-level Scorching Ray, 8 rays, 2d6 + 6d8",
            count=8,
            attack_bonus=11,
            target_ac=23,
            damage=(_dice(2, 6, "Scorching Ray"), _dice(6, 8, "CME8")),
        ),
        AttackEvent(
            name="Action Surge Attack action: Eldritch Blast replaces one Valor attack, 4 beams, 1d10 + 5 + 6d8",
            count=4,
            attack_bonus=11,
            target_ac=23,
            damage=(_dice(1, 10, "Eldritch Blast"), _dice(6, 8, "CME8")),
            flat_damage=5,
        ),
        AttackEvent(
            name=f"Action Surge Attack action plus Battle Magic: {extra_attack.name}",
            count=2,
            attack_bonus=extra_attack.attack_bonus,
            damage=extra_attack.damage,
            flat_damage=extra_attack.flat_damage,
            advantage=extra_attack.advantage,
            target_ac=extra_attack.target_ac,
            crit_min=extra_attack.crit_min,
            crit_on_hit=extra_attack.crit_on_hit,
            miss_damage=extra_attack.miss_damage,
            crit_flat_damage=extra_attack.crit_flat_damage,
            natural_20_flat_damage=extra_attack.natural_20_flat_damage,
        ),
    )


def _valor_bard_turret(
    name: str,
    battle_magic_attack: AttackEvent,
    notes: tuple[str, ...],
    *,
    exclude_from_calibration: bool = False,
) -> DamageRoutine:
    return DamageRoutine(
        name=name,
        level=20,
        category="close_burst",
        events=_valor_bard_turret_events(battle_magic_attack),
        burst_window="prebuffed",
        recovery="long_rest",
        range_band="15",
        setup="CME is already active; Action Surge supplies a Valor Attack action with one Eldritch Blast replacement and one weapon attack; Battle Magic supplies a second weapon attack as a bonus action.",
        resources=("8th-level slot: CME", "7th-level slot: Scorching Ray", "Action Surge", "Battle Magic", "concentration"),
        notes=notes,
        option_name="Valor Bard16 / Warlock2 / Fighter2 CME Turret",
        exclude_from_calibration=exclude_from_calibration,
        calibration_role="peak_only",
        execution=_execution(
            rounds=(
                _round("precombat", -1, actions=("Cast CME8",), action_types=("magic",)),
                _round(
                    "combat",
                    1,
                    actions=("Cast Scorching Ray7", "Valor Attack action: Eldritch Blast replacement plus weapon attack"),
                    action_types=("magic", "attack"),
                    bonus_actions=("Battle Magic weapon attack",),
                    extra_action_sources=("Action Surge",),
                    extra_action_allowed_types=(("attack", "other"),),
                ),
            ),
            preparation_time="1 action immediately before combat; CME lasts up to 10 minutes",
            duration="CME up to 10 minutes; burst measured for one turret turn",
            concentration=True,
            resource_uses=(
                _resource("8th-level spell slot", "long_rest", timing="preparation", kind="spell_slot", phase="precombat", round_number=-1),
                _resource("7th-level spell slot", "long_rest", kind="spell_slot"),
                _resource("Action Surge", "short_rest"),
            ),
            target_access="all spell and weapon attacks require the target within the 15-foot CME emanation",
            failure_points=("concentration loss", "target outside 15 feet", "attack misses", "precombat setup unavailable"),
        ),
    )


def valor_bard_warlock_fighter_turret_longbow_20() -> DamageRoutine:
    return _valor_bard_turret(
        "Valor Bard16 Warlock2 Fighter2 CME Turret Longbow Battle Magic",
        AttackEvent(
            name="Battle Magic longbow, 1d8 + 5 + 6d8",
            count=1,
            attack_bonus=13,
            target_ac=23,
            damage=(_dice(1, 8, "longbow"), _dice(6, 8, "CME8")),
            flat_damage=5,
        ),
        ("No Illusionist's Bracers. Longbow has no Vex branch.",),
    )


def valor_bard_warlock_fighter_turret_shortbow_20() -> DamageRoutine:
    base = _valor_bard_turret(
        "Valor Bard16 Warlock2 Fighter2 CME Turret Shortbow Battle Magic",
        AttackEvent(
            name="Shortbow attacks, 1d6 + 5 + 6d8",
            count=1,
            attack_bonus=13,
            target_ac=23,
            damage=(_dice(1, 6, "shortbow"), _dice(6, 8, "CME8")),
            flat_damage=5,
        ),
        (
            "No Illusionist's Bracers. Order the Valor Attack as Eldritch Blast first and the normal shortbow attack second, so a hit can give Vex Advantage to the Battle Magic shortbow attack.",
        ),
    )
    return replace(
        base,
        events=base.events[:2],
        vex_events=(
            VexChainEvent(
                name="Valor shortbow then Battle Magic shortbow Vex chain, 1d6 + 5 + 6d8",
                count=2,
                attack_bonus=13,
                target_ac=23,
                damage=(_dice(1, 6, "shortbow"), _dice(6, 8, "CME8")),
                flat_damage=5,
            ),
        ),
    )


def valor_bard_warlock_fighter_turret_shortbow_prior_vex_20() -> DamageRoutine:
    base = valor_bard_warlock_fighter_turret_shortbow_20()
    return replace(
        base,
        name="Valor Bard16 Warlock2 Fighter2 CME Turret Shortbow Battle Magic Prior Vex (Invalid Legacy Assumption)",
        exclude_from_calibration=True,
        notes=base.notes
        + (
            "A same-target prior-turn Vex benefit would be consumed by the first Scorching Ray attack roll, so no extra prior-Vex Advantage is added. This retained row documents and excludes the old assumption.",
        ),
    )


def valor_bard_warlock_fighter_turret_dual_scimitar_20() -> DamageRoutine:
    return DamageRoutine(
        name="Valor Bard16 Warlock2 Fighter2 CME Turret Dual Scimitar",
        level=20,
        category="close_burst",
        events=(
            AttackEvent(
                name="7th-level Scorching Ray, 8 rays, 2d6 + 6d8",
                count=8,
                attack_bonus=11,
                target_ac=23,
                damage=(_dice(2, 6, "Scorching Ray"), _dice(6, 8, "CME8")),
            ),
            AttackEvent(
                name="Action Surge Attack action: Eldritch Blast replacing one Valor attack, 4 beams, 1d10 + 5 + 6d8",
                count=4,
                attack_bonus=11,
                target_ac=23,
                damage=(_dice(1, 10, "Eldritch Blast"), _dice(6, 8, "CME8")),
                flat_damage=5,
            ),
            AttackEvent(
                name="Action Surge Attack action: main-hand scimitar, 1d6 + 5 + 6d8",
                count=1,
                attack_bonus=11,
                target_ac=23,
                damage=(_dice(1, 6, "scimitar"), _dice(6, 8, "CME8")),
                flat_damage=5,
            ),
            AttackEvent(
                name="Action Surge Attack action: Nick off-hand scimitar, 1d6 + 5 + 6d8",
                count=1,
                attack_bonus=11,
                target_ac=23,
                damage=(_dice(1, 6, "scimitar"), _dice(6, 8, "CME8")),
                flat_damage=5,
            ),
            AttackEvent(
                name="Battle Magic bonus-action scimitar, 1d6 + 5 + 6d8",
                count=1,
                attack_bonus=11,
                target_ac=23,
                damage=(_dice(1, 6, "scimitar"), _dice(6, 8, "CME8")),
                flat_damage=5,
            ),
        ),
        burst_window="prebuffed",
        recovery="long_rest",
        range_band="5",
        setup="CME is already active; Scorching Ray is cast with the normal action; Action Surge supplies an Attack action using Valor cantrip replacement; the bonus action is a weapon attack rather than Illusionist's Bracers.",
        resources=(
            "8th-level slot: CME",
            "7th-level slot: Scorching Ray",
            "Action Surge",
            "Spell Sniper",
            "Weapon Mastery: Nick",
            "concentration",
        ),
        notes=(
            "Default optimized branch without Illusionist's Bracers.",
            "Spell Sniper is assumed to remove adjacent ranged-spell disadvantage.",
            "Three scimitar hits are modeled with Two-Weapon Fighting ability damage from the Fighter fighting style.",
            "No Advantage, paralysis, or prior Vex is assumed.",
            "Start with one scimitar and one free hand for Eldritch Blast, then draw the second scimitar as part of the remaining weapon attack before the Nick attack.",
        ),
        option_name="Valor Bard16 / Warlock2 / Fighter2 CME Turret",
        calibration_role="peak_only",
        execution=_valor_dual_execution("Battle Magic scimitar attack"),
    )


def valor_bard_warlock_fighter_turret_vorpal_dual_scimitar_20() -> DamageRoutine:
    return DamageRoutine(
        name="Valor Bard16 Warlock2 Fighter2 CME Turret Vorpal Dual Scimitar",
        level=20,
        category="close_burst",
        events=(
            AttackEvent(
                name="7th-level Scorching Ray, 8 rays, 2d6 + 6d8",
                count=8,
                attack_bonus=11,
                target_ac=23,
                damage=(_dice(2, 6, "Scorching Ray"), _dice(6, 8, "CME8")),
            ),
            AttackEvent(
                name="Action Surge Attack action: Eldritch Blast replacing one Valor attack, 4 beams, 1d10 + 5 + 6d8",
                count=4,
                attack_bonus=11,
                target_ac=23,
                damage=(_dice(1, 10, "Eldritch Blast"), _dice(6, 8, "CME8")),
                flat_damage=5,
            ),
            AttackEvent(
                name="Action Surge Attack action: Vorpal main-hand scimitar, 1d6 + 8 + 6d8",
                count=1,
                attack_bonus=14,
                target_ac=23,
                damage=(_dice(1, 6, "vorpal scimitar"), _dice(6, 8, "CME8")),
                flat_damage=8,
                natural_20_flat_damage=30,
            ),
            AttackEvent(
                name="Action Surge Attack action: ordinary Nick off-hand scimitar, 1d6 + 5 + 6d8",
                count=1,
                attack_bonus=11,
                target_ac=23,
                damage=(_dice(1, 6, "scimitar"), _dice(6, 8, "CME8")),
                flat_damage=5,
            ),
            AttackEvent(
                name="Battle Magic bonus-action Vorpal scimitar, 1d6 + 8 + 6d8",
                count=1,
                attack_bonus=14,
                target_ac=23,
                damage=(_dice(1, 6, "vorpal scimitar"), _dice(6, 8, "CME8")),
                flat_damage=8,
                natural_20_flat_damage=30,
            ),
        ),
        burst_window="prebuffed",
        recovery="long_rest",
        range_band="5",
        setup="CME is already active; Scorching Ray is cast with the normal action; Action Surge supplies an Attack action using Valor cantrip replacement; Battle Magic supplies the bonus-action weapon attack. The target cannot be beheaded.",
        resources=(
            "8th-level slot: CME",
            "7th-level slot: Scorching Ray",
            "Action Surge",
            "Vorpal Scimitar",
            "Spell Sniper",
            "Weapon Mastery: Nick",
            "concentration",
            "1 attunement",
        ),
        notes=(
            "Item-dependent branch with one Vorpal Scimitar, one ordinary Scimitar, and no Illusionist's Bracers; the same Vorpal weapon makes the main-hand and Battle Magic attacks.",
            "Only one Vorpal Scimitar is attuned because the 2024 Attunement rules prohibit attuning to multiple copies of the same item.",
            "Spell Sniper is assumed to remove adjacent ranged-spell disadvantage.",
            "Three scimitar hits are modeled with Two-Weapon Fighting ability damage from the Fighter fighting style.",
            "Vorpal +30 is modeled only on a natural d20 roll of 20 because the target cannot be beheaded.",
            "No Advantage, paralysis, or prior Vex is assumed.",
        ),
        option_name="Valor Bard16 / Warlock2 / Fighter2 CME Turret",
        variant="item_ceiling",
        execution=_valor_dual_execution("Battle Magic Vorpal scimitar attack"),
    )


def valor_bard_warlock_fighter_turret_bracers_dual_scimitar_20() -> DamageRoutine:
    return DamageRoutine(
        name="Valor Bard16 Warlock2 Fighter2 CME Turret Bracers Dual Scimitar",
        level=20,
        category="close_burst",
        events=(
            AttackEvent(
                name="7th-level Scorching Ray, 8 rays, 2d6 + 6d8",
                count=8,
                attack_bonus=11,
                target_ac=23,
                damage=(_dice(2, 6, "Scorching Ray"), _dice(6, 8, "CME8")),
            ),
            AttackEvent(
                name="Action Surge Attack action: Eldritch Blast replacing one Valor attack, 4 beams, 1d10 + 5 + 6d8",
                count=4,
                attack_bonus=11,
                target_ac=23,
                damage=(_dice(1, 10, "Eldritch Blast"), _dice(6, 8, "CME8")),
                flat_damage=5,
            ),
            AttackEvent(
                name="Action Surge Attack action: main-hand scimitar, 1d6 + 5 + 6d8",
                count=1,
                attack_bonus=11,
                target_ac=23,
                damage=(_dice(1, 6, "scimitar"), _dice(6, 8, "CME8")),
                flat_damage=5,
            ),
            AttackEvent(
                name="Action Surge Attack action: Nick off-hand scimitar, 1d6 + 5 + 6d8",
                count=1,
                attack_bonus=11,
                target_ac=23,
                damage=(_dice(1, 6, "scimitar"), _dice(6, 8, "CME8")),
                flat_damage=5,
            ),
            AttackEvent(
                name="Illusionist's Bracers bonus action: Eldritch Blast, 4 beams, 1d10 + 5 + 6d8",
                count=4,
                attack_bonus=11,
                target_ac=23,
                damage=(_dice(1, 10, "Eldritch Blast"), _dice(6, 8, "CME8")),
                flat_damage=5,
            ),
        ),
        burst_window="prebuffed",
        recovery="long_rest",
        range_band="5",
        setup="CME is already active; Scorching Ray is cast with the normal action; Action Surge supplies an Attack action using Valor cantrip replacement; Illusionist's Bracers repeat Eldritch Blast as the bonus action.",
        resources=(
            "8th-level slot: CME",
            "7th-level slot: Scorching Ray",
            "Action Surge",
            "Illusionist's Bracers",
            "Spell Sniper",
            "Weapon Mastery: Nick",
            "concentration",
        ),
        notes=(
            "Extreme item-dependent branch. Spell Sniper is assumed to remove adjacent ranged-spell disadvantage.",
            "Two scimitar hits are modeled with Two-Weapon Fighting ability damage from the Fighter fighting style.",
            "No Advantage, paralysis, or prior Vex is assumed.",
            "Start with one scimitar and one free hand; draw the second for the weapon sequence, then stow one after Nick before the Bracers bonus-action Eldritch Blast.",
        ),
        option_name="Valor Bard16 / Warlock2 / Fighter2 CME Turret",
        variant="item_ceiling",
        execution=_valor_dual_execution("Illusionist's Bracers Eldritch Blast"),
    )


def valor_bard_warlock_fighter_turret_bracers_vorpal_dual_scimitar_20() -> DamageRoutine:
    return DamageRoutine(
        name="Valor Bard16 Warlock2 Fighter2 CME Turret Bracers Vorpal Dual Scimitar",
        level=20,
        category="close_burst",
        events=(
            AttackEvent(
                name="7th-level Scorching Ray, 8 rays, 2d6 + 6d8",
                count=8,
                attack_bonus=11,
                target_ac=23,
                damage=(_dice(2, 6, "Scorching Ray"), _dice(6, 8, "CME8")),
            ),
            AttackEvent(
                name="Action Surge Attack action: Eldritch Blast replacing one Valor attack, 4 beams, 1d10 + 5 + 6d8",
                count=4,
                attack_bonus=11,
                target_ac=23,
                damage=(_dice(1, 10, "Eldritch Blast"), _dice(6, 8, "CME8")),
                flat_damage=5,
            ),
            AttackEvent(
                name="Action Surge Attack action: Vorpal main-hand scimitar, 1d6 + 8 + 6d8",
                count=1,
                attack_bonus=14,
                target_ac=23,
                damage=(_dice(1, 6, "vorpal scimitar"), _dice(6, 8, "CME8")),
                flat_damage=8,
                natural_20_flat_damage=30,
            ),
            AttackEvent(
                name="Action Surge Attack action: ordinary Nick off-hand scimitar, 1d6 + 5 + 6d8",
                count=1,
                attack_bonus=11,
                target_ac=23,
                damage=(_dice(1, 6, "scimitar"), _dice(6, 8, "CME8")),
                flat_damage=5,
            ),
            AttackEvent(
                name="Illusionist's Bracers bonus action: Eldritch Blast, 4 beams, 1d10 + 5 + 6d8",
                count=4,
                attack_bonus=11,
                target_ac=23,
                damage=(_dice(1, 10, "Eldritch Blast"), _dice(6, 8, "CME8")),
                flat_damage=5,
            ),
        ),
        burst_window="prebuffed",
        recovery="long_rest",
        range_band="5",
        setup="CME is already active; Scorching Ray is cast with the normal action; Action Surge supplies an Attack action using Valor cantrip replacement; Illusionist's Bracers repeat Eldritch Blast as the bonus action. The target cannot be beheaded.",
        resources=(
            "8th-level slot: CME",
            "7th-level slot: Scorching Ray",
            "Action Surge",
            "Illusionist's Bracers",
            "Vorpal Scimitar",
            "Spell Sniper",
            "Weapon Mastery: Nick",
            "concentration",
            "2 attunements",
        ),
        notes=(
            "Extreme item-dependent branch with exactly two attunements: Illusionist's Bracers and one Vorpal Scimitar; the Nick off-hand is an ordinary Scimitar.",
            "Only one Vorpal Scimitar is attuned because the 2024 Attunement rules prohibit attuning to multiple copies of the same item.",
            "Spell Sniper is assumed to remove adjacent ranged-spell disadvantage.",
            "Two scimitar hits are modeled with Two-Weapon Fighting ability damage from the Fighter fighting style.",
            "Vorpal +30 is modeled only on a natural d20 roll of 20 because the target cannot be beheaded.",
            "No Advantage, paralysis, or prior Vex is assumed.",
            "Start with one scimitar and one free hand; draw the second for the weapon sequence, then stow one after Nick before the Bracers bonus-action Eldritch Blast.",
        ),
        option_name="Valor Bard16 / Warlock2 / Fighter2 CME Turret",
        variant="item_ceiling",
        execution=_valor_dual_execution("Illusionist's Bracers Eldritch Blast"),
    )


def _paralyzed(event: AttackEvent) -> AttackEvent:
    return AttackEvent(
        name=f"Paralyzed target: {event.name}",
        count=event.count,
        attack_bonus=event.attack_bonus,
        damage=event.damage,
        flat_damage=event.flat_damage,
        miss_damage=event.miss_damage,
        advantage="advantage",
        target_ac=event.target_ac,
        crit_min=event.crit_min,
        crit_on_hit=True,
        crit_flat_damage=event.crit_flat_damage,
        natural_20_flat_damage=event.natural_20_flat_damage,
        round_number=event.round_number,
    )


def _paralyzed_miss_reroll(event: MissRerollEvent) -> MissRerollEvent:
    return MissRerollEvent(
        name=f"{event.name} against Paralyzed target",
        trigger_event_names=tuple(f"Paralyzed target: {name}" for name in event.trigger_event_names),
        uses=event.uses,
        round_number=event.round_number,
        reroll_mode=event.reroll_mode,
    )


def valor_bard_warlock_fighter_turret_bracers_vorpal_dual_scimitar_paralyzed_20() -> DamageRoutine:
    base = valor_bard_warlock_fighter_turret_bracers_vorpal_dual_scimitar_20()
    return DamageRoutine(
        name="Valor Bard16 Warlock2 Fighter2 CME Turret Bracers Vorpal Dual Scimitar Paralyzed",
        level=20,
        category="close_burst",
        events=tuple(_paralyzed(event) for event in base.events),
        burst_window=base.burst_window,
        recovery=base.recovery,
        range_band=base.range_band,
        setup=f"{base.setup} Target is Paralyzed and all attacks are made within 5 feet.",
        resources=base.resources + ("Paralyzed target",),
        notes=tuple(note for note in base.notes if "No Advantage" not in note)
        + (
            "Condition-dependent branch: attacks have Advantage and any hit from within 5 feet is a critical hit.",
            "Flat damage is not doubled; all damage dice on the attack are doubled.",
        ),
        option_name=base.option_name,
        variant="condition_ceiling",
        execution=_external_condition_execution(base.execution, "Paralyzed"),
    )


@_models_fighter_studied_attacks
def champion_polearm_gwf_20() -> DamageRoutine:
    return DamageRoutine(
        name="Champion 20 Polearm GWF GWM/PAM",
        level=20,
        category="close_burst",
        events=(
            AttackEvent(
                name="Greatsword Attack-action hits, 7 attacks, 2d6 GWF + STR + GWM",
                count=7,
                attack_bonus=11,
                target_ac=23,
                damage=(_gwf(2, 6, "greatsword"),),
                flat_damage=11,
                miss_damage=5,
                crit_min=18,
            ),
            AttackEvent(
                name="Glaive final Attack-action hit, 1 attack, 1d10 GWF + STR + GWM",
                count=1,
                attack_bonus=11,
                target_ac=23,
                damage=(_gwf(1, 10, "glaive"),),
                flat_damage=11,
                miss_damage=5,
                crit_min=18,
            ),
            AttackEvent(
                name="Polearm Master bonus attack, 1d4 GWF + STR",
                count=1,
                attack_bonus=11,
                target_ac=23,
                damage=(_gwf(1, 4, "glaive haft"),),
                flat_damage=5,
                miss_damage=5,
                crit_min=18,
            ),
        ),
        miss_reroll_events=(
            MissRerollEvent(
                name="Champion Heroic Inspiration rerolls one missed attack",
                trigger_event_names=(
                    "Greatsword Attack-action hits, 7 attacks, 2d6 GWF + STR + GWM",
                    "Glaive final Attack-action hit, 1 attack, 1d10 GWF + STR + GWM",
                    "Polearm Master bonus attack, 1d4 GWF + STR",
                ),
            ),
        ),
        burst_window="cold_start",
        recovery="short_rest",
        range_band="5",
        setup="Action Surge is used; Greatsword is used until the final Attack-action hit, then Glaive enables Polearm Master.",
        resources=("Action Surge", "Great Weapon Fighting", "Great Weapon Master", "Polearm Master", "Weapon Mastery: Graze"),
        notes=(
            "GWM damage applies to Attack-action hits only, not the Polearm Master bonus attack.",
            "GWF is modeled with the broad 2024 benchmark reading: eligible attack damage dice of 1-2 count as 3.",
            "Graze miss damage is Strength modifier only and does not trigger GWM.",
            "Champion level 15+ crits on 18-20 with weapon attacks and Unarmed Strikes.",
            "Champion level 10+ is modeled as spending one Heroic Inspiration reroll on the first missed attack in the burst turn.",
            "The bonus action is committed to Polearm Master; conditional Hew is excluded rather than double-counted.",
        ),
        execution=_fighter_surge_execution(),
    )


@_models_fighter_studied_attacks
def battle_master_polearm_gwf_20() -> DamageRoutine:
    return DamageRoutine(
        name="Battle Master 20 Polearm GWF GWM/PAM",
        level=20,
        category="close_burst",
        events=(
            AttackEvent(
                name="Greatsword Attack-action hits, 7 attacks, 2d6 GWF + STR + GWM",
                count=7,
                attack_bonus=11,
                target_ac=23,
                damage=(_gwf(2, 6, "greatsword"),),
                flat_damage=11,
                miss_damage=5,
            ),
            AttackEvent(
                name="Glaive final Attack-action hit, 1 attack, 1d10 GWF + STR + GWM",
                count=1,
                attack_bonus=11,
                target_ac=23,
                damage=(_gwf(1, 10, "glaive"),),
                flat_damage=11,
                miss_damage=5,
            ),
            AttackEvent(
                name="Polearm Master bonus attack, 1d4 GWF + STR",
                count=1,
                attack_bonus=11,
                target_ac=23,
                damage=(_gwf(1, 4, "glaive haft"),),
                flat_damage=5,
                miss_damage=5,
            ),
        ),
        hit_pool_events=(
            HitPoolDamageEvent(
                name="Superiority dice spent on successful hits, up to 6d12 plus one Relentless d8",
                trigger_event_names=(
                    "Greatsword Attack-action hits, 7 attacks, 2d6 GWF + STR + GWM",
                    "Glaive final Attack-action hit, 1 attack, 1d10 GWF + STR + GWM",
                    "Polearm Master bonus attack, 1d4 GWF + STR",
                ),
                dice_count=7,
                die_sides=12,
                die_sides_sequence=(12, 12, 12, 12, 12, 12, 8),
            ),
        ),
        burst_window="cold_start",
        recovery="short_rest",
        range_band="5",
        setup="Action Surge and superiority dice are committed; Greatsword is used until the final Attack-action hit, then Glaive enables Polearm Master.",
        resources=("Action Surge", "Great Weapon Fighting", "Great Weapon Master", "Polearm Master", "Weapon Mastery: Graze", "6 superiority dice", "Relentless d8"),
        notes=(
            "GWM damage applies to Attack-action hits only, not the Polearm Master bonus attack.",
            "GWF is modeled with the broad 2024 benchmark reading: eligible attack damage dice of 1-2 count as 3.",
            "Graze miss damage is Strength modifier only and does not trigger GWM.",
            "Six d12 superiority dice and the once-per-turn Relentless d8 are modeled as a heterogeneous pool spent only on successful hits.",
            "The bonus action is committed to Polearm Master; maneuvers that spend a bonus action are excluded.",
        ),
        execution=_fighter_surge_execution(
            resource_uses=(_resource("Superiority Dice", "short_rest", amount=6, available=6),),
        ),
    )


@_models_fighter_studied_attacks
def eldritch_knight_polearm_gwf_cme_true_strike_20() -> DamageRoutine:
    return DamageRoutine(
        name="Eldritch Knight 20 Polearm GWF GWM/PAM CME4 True Strike",
        level=20,
        category="close_burst",
        events=(
            AttackEvent(
                name="Greatsword Attack-action hits, 5 attacks, 2d6 GWF + STR + GWM + CME4",
                count=5,
                attack_bonus=11,
                target_ac=23,
                damage=(_gwf(2, 6, "greatsword"), _gwf(2, 8, "CME4")),
                flat_damage=11,
                miss_damage=5,
            ),
            AttackEvent(
                name="Greatsword True Strike replacements, 2 attacks, 2d6 GWF + STR + GWM + CME4 + 3d6 radiant",
                count=2,
                attack_bonus=11,
                target_ac=23,
                damage=(_gwf(2, 6, "greatsword"), _gwf(2, 8, "CME4"), _gwf(3, 6, "True Strike")),
                flat_damage=11,
                miss_damage=5,
            ),
            AttackEvent(
                name="Glaive final Attack-action hit, 1 attack, 1d10 GWF + STR + GWM + CME4",
                count=1,
                attack_bonus=11,
                target_ac=23,
                damage=(_gwf(1, 10, "glaive"), _gwf(2, 8, "CME4")),
                flat_damage=11,
                miss_damage=5,
            ),
            AttackEvent(
                name="Polearm Master bonus attack, 1d4 GWF + STR + CME4",
                count=1,
                attack_bonus=11,
                target_ac=23,
                damage=(_gwf(1, 4, "glaive haft"), _gwf(2, 8, "CME4")),
                flat_damage=5,
                miss_damage=5,
            ),
        ),
        burst_window="prebuffed",
        recovery="long_rest",
        range_band="5",
        setup="CME4 is already active; Action Surge creates two Attack actions, each replacing one attack with PHB 2024 True Strike.",
        resources=("4th-level slot: CME", "Action Surge", "Great Weapon Fighting", "Great Weapon Master", "Polearm Master", "Weapon Mastery: Graze", "War Magic", "True Strike", "concentration"),
        notes=(
            "This ordinary EK row uses PHB 2024 True Strike rather than Booming Blade.",
            "GWM damage applies to Attack-action hits only, not the Polearm Master bonus attack.",
            "CME and True Strike dice are included in the broad GWF dice-floor benchmark; this is table-sensitive.",
            "Graze miss damage is Strength modifier only and does not trigger CME, True Strike, or GWM.",
        ),
        calibration_role="peak_only",
        execution=_fighter_surge_execution(
            precombat_action="Cast CME4",
            concentration=True,
            duration="CME up to 10 minutes; burst measured for one Action Surge turn",
            resource_uses=(
                _resource("4th-level spell slot", "long_rest", timing="preparation", kind="spell_slot", phase="precombat", round_number=-1),
            ),
            failure_points=("concentration loss", "target outside 5 feet", "attack misses", "precombat setup unavailable"),
        ),
    )


@_models_fighter_studied_attacks
def fighter_vorpal_polearm_cme4_20() -> DamageRoutine:
    return DamageRoutine(
        name="Fighter 20 Vorpal Polearm CME4",
        level=20,
        category="close_burst",
        events=(
            AttackEvent(
                name="Vorpal Greatsword Attack-action hits, 7 attacks, 2d6 GWF + STR + Vorpal + GWM + CME4",
                count=7,
                attack_bonus=14,
                target_ac=23,
                damage=(_gwf(2, 6, "vorpal greatsword"), _gwf(2, 8, "CME4")),
                flat_damage=14,
                miss_damage=5,
                natural_20_flat_damage=30,
            ),
            AttackEvent(
                name="Ordinary Glaive final Attack-action hit, 1 attack, 1d10 GWF + STR + GWM + CME4",
                count=1,
                attack_bonus=11,
                target_ac=23,
                damage=(_gwf(1, 10, "ordinary glaive"), _gwf(2, 8, "CME4")),
                flat_damage=11,
                miss_damage=5,
            ),
            AttackEvent(
                name="Ordinary Glaive Polearm Master bonus attack, 1d4 GWF + STR + CME4",
                count=1,
                attack_bonus=11,
                target_ac=23,
                damage=(_gwf(1, 4, "ordinary glaive haft"), _gwf(2, 8, "CME4")),
                flat_damage=5,
                miss_damage=5,
            ),
        ),
        burst_window="prebuffed",
        recovery="dawn",
        range_band="5",
        setup="CME4 is pre-cast from a specific Enspelled Weapon (Level 4) charge; Action Surge is used; the target cannot be beheaded.",
        resources=("Enspelled Weapon (Level 4): CME4", "Vorpal Greatsword", "ordinary Glaive", "Action Surge", "Great Weapon Fighting", "Great Weapon Master", "Polearm Master", "Weapon Mastery: Graze", "concentration", "2 attunements"),
        notes=(
            "Item-ceiling branch with two attunements: Enspelled Weapon and one Vorpal Greatsword; the Glaive is ordinary.",
            "The 2024 attunement rule forbids attuning to multiple copies of one item, so a second Vorpal Sword variant cannot be used for the Glaive attacks.",
            "This is a no-subclass Fighter comparison row with no Champion crit expansion or Heroic Inspiration reroll.",
            "GWM damage applies to Attack-action hits only, not the Polearm Master bonus attack.",
            "Vorpal +30 is modeled only on a natural d20 roll of 20 because the target cannot be beheaded.",
            "CME dice are included in the broad GWF dice-floor benchmark; this is table-sensitive.",
            "XDMG Enspelled Weapon binds a spell of its listed level, so this legal ceiling uses the level-4 variant and base CME4 rather than an illegal upcast CME8.",
            "The Enspelled Weapon has 6 charges and regains 1d6 charges at dawn; one CME can persist across later turns while concentration holds.",
        ),
        option_name="Fighter 20 Polearm GWF GWM/PAM",
        variant="item_ceiling",
        execution=_fighter_cme4_item_execution("Polearm Master attack"),
    )


@_models_fighter_studied_attacks
def fighter_vorpal_polearm_cme4_paralyzed_20() -> DamageRoutine:
    base = fighter_vorpal_polearm_cme4_20()
    return DamageRoutine(
        name="Fighter 20 Vorpal Polearm CME4 Paralyzed",
        level=base.level,
        category=base.category,
        events=tuple(_paralyzed(event) for event in base.events),
        burst_window=base.burst_window,
        recovery=base.recovery,
        range_band=base.range_band,
        setup=f"{base.setup} Target is Paralyzed and all attacks are made within 5 feet.",
        resources=base.resources + ("Paralyzed target",),
        notes=base.notes
        + (
            "Condition-dependent branch: attacks have Advantage and any hit from within 5 feet is a critical hit.",
            "Flat damage is not doubled; all damage dice on the attack are doubled.",
            "Graze miss damage still applies on misses but does not trigger CME, Vorpal, or GWM.",
        ),
        option_name=base.option_name,
        variant="condition_ceiling",
        execution=_external_condition_execution(base.execution, "Paralyzed"),
    )


@_models_fighter_studied_attacks
def champion_vorpal_polearm_cme4_20() -> DamageRoutine:
    return DamageRoutine(
        name="Champion 20 Vorpal Polearm CME4",
        level=20,
        category="close_burst",
        events=(
            AttackEvent(
                name="Vorpal Greatsword Attack-action hits, 7 attacks, 2d6 GWF + STR + Vorpal + GWM + CME4",
                count=7,
                attack_bonus=14,
                target_ac=23,
                damage=(_gwf(2, 6, "vorpal greatsword"), _gwf(2, 8, "CME4")),
                flat_damage=14,
                miss_damage=5,
                crit_min=18,
                natural_20_flat_damage=30,
            ),
            AttackEvent(
                name="Ordinary Glaive final Attack-action hit, 1 attack, 1d10 GWF + STR + GWM + CME4",
                count=1,
                attack_bonus=11,
                target_ac=23,
                damage=(_gwf(1, 10, "ordinary glaive"), _gwf(2, 8, "CME4")),
                flat_damage=11,
                miss_damage=5,
                crit_min=18,
            ),
            AttackEvent(
                name="Ordinary Glaive Polearm Master bonus attack, 1d4 GWF + STR + CME4",
                count=1,
                attack_bonus=11,
                target_ac=23,
                damage=(_gwf(1, 4, "ordinary glaive haft"), _gwf(2, 8, "CME4")),
                flat_damage=5,
                miss_damage=5,
                crit_min=18,
            ),
        ),
        miss_reroll_events=(
            MissRerollEvent(
                name="Champion Heroic Inspiration rerolls one missed attack",
                trigger_event_names=(
                    "Vorpal Greatsword Attack-action hits, 7 attacks, 2d6 GWF + STR + Vorpal + GWM + CME4",
                    "Ordinary Glaive final Attack-action hit, 1 attack, 1d10 GWF + STR + GWM + CME4",
                    "Ordinary Glaive Polearm Master bonus attack, 1d4 GWF + STR + CME4",
                ),
                reroll_mode="one_d20",
            ),
        ),
        burst_window="prebuffed",
        recovery="dawn",
        range_band="5",
        setup="CME4 is pre-cast from a specific Enspelled Weapon (Level 4) charge; Action Surge is used; the target cannot be beheaded.",
        resources=("Enspelled Weapon (Level 4): CME4", "Vorpal Greatsword", "ordinary Glaive", "Action Surge", "Great Weapon Fighting", "Great Weapon Master", "Polearm Master", "Weapon Mastery: Graze", "concentration", "2 attunements"),
        notes=(
            "Item-ceiling branch with two attunements: Enspelled Weapon and one Vorpal Greatsword; the Glaive is ordinary.",
            "The 2024 attunement rule forbids attuning to multiple copies of one item, so a second Vorpal Sword variant cannot be used for the Glaive attacks.",
            "GWM damage applies to Attack-action hits only, not the Polearm Master bonus attack.",
            "Vorpal +30 is modeled only on a natural d20 roll of 20 because the target cannot be beheaded.",
            "CME dice are included in the broad GWF dice-floor benchmark; this is table-sensitive.",
            "Champion level 10+ is modeled as spending one Heroic Inspiration reroll on the first missed attack in the burst turn.",
            "XDMG Enspelled Weapon binds a spell of its listed level, so this legal ceiling uses the level-4 variant and base CME4 rather than an illegal upcast CME8.",
            "The Enspelled Weapon has 6 charges and regains 1d6 charges at dawn; one CME can persist across later turns while concentration holds.",
        ),
        option_name="Champion 20 Polearm GWF GWM/PAM",
        variant="item_ceiling",
        execution=_fighter_cme4_item_execution("Polearm Master attack"),
    )


@_models_fighter_studied_attacks
def champion_vorpal_polearm_cme4_paralyzed_20() -> DamageRoutine:
    base = champion_vorpal_polearm_cme4_20()
    return DamageRoutine(
        name="Champion 20 Vorpal Polearm CME4 Paralyzed",
        level=base.level,
        category=base.category,
        events=tuple(_paralyzed(event) for event in base.events),
        miss_reroll_events=tuple(_paralyzed_miss_reroll(event) for event in base.miss_reroll_events),
        burst_window=base.burst_window,
        recovery=base.recovery,
        range_band=base.range_band,
        setup=f"{base.setup} Target is Paralyzed and all attacks are made within 5 feet.",
        resources=base.resources + ("Paralyzed target",),
        notes=base.notes
        + (
            "Condition-dependent branch: attacks have Advantage and any hit from within 5 feet is a critical hit.",
            "Flat damage is not doubled; all damage dice on the attack are doubled.",
            "Graze miss damage still applies on misses but does not trigger CME, Vorpal, or GWM.",
            "Heroic Inspiration rerolls only one d20; the other die from Advantage remains in the attack roll.",
            "Single-target damage above the target's remaining HP is overkill; this condition ceiling requires another reachable Paralyzed target to convert later attacks into encounter impact.",
        ),
        option_name=base.option_name,
        variant="condition_ceiling",
        execution=_external_condition_execution(base.execution, "Paralyzed"),
    )


@_models_fighter_studied_attacks
def eldritch_knight_vorpal_cme4_bracers_booming_blade_20() -> DamageRoutine:
    return DamageRoutine(
        name="Eldritch Knight 20 Vorpal Greatsword CME4 Bracers Booming Blade",
        level=20,
        category="close_burst",
        events=(
            AttackEvent(
                name="Vorpal Greatsword Attack-action hits, 6 attacks, 2d6 GWF + STR + Vorpal + GWM + CME4",
                count=6,
                attack_bonus=14,
                target_ac=23,
                damage=(_gwf(2, 6, "vorpal greatsword"), _gwf(2, 8, "CME4")),
                flat_damage=14,
                miss_damage=5,
                natural_20_flat_damage=30,
            ),
            AttackEvent(
                name="Attack-action Booming Blade replacements, 2 attacks, 2d6 GWF + STR + Vorpal + GWM + CME4 + 3d8 thunder",
                count=2,
                attack_bonus=14,
                target_ac=23,
                damage=(_gwf(2, 6, "vorpal greatsword"), _gwf(2, 8, "CME4"), _gwf(3, 8, "Booming Blade")),
                flat_damage=14,
                miss_damage=5,
                natural_20_flat_damage=30,
            ),
            AttackEvent(
                name="Illusionist's Bracers bonus-action Booming Blade, 2d6 GWF + STR + Vorpal + CME4 + 3d8 thunder",
                count=1,
                attack_bonus=14,
                target_ac=23,
                damage=(_gwf(2, 6, "vorpal greatsword"), _gwf(2, 8, "CME4"), _gwf(3, 8, "Booming Blade")),
                flat_damage=8,
                miss_damage=5,
                natural_20_flat_damage=30,
            ),
        ),
        burst_window="prebuffed",
        recovery="dawn",
        range_band="5",
        setup="CME4 is pre-cast from a specific Enspelled Weapon (Level 4) charge; Action Surge creates two Attack actions, and Illusionist's Bracers repeats Booming Blade as a bonus action.",
        resources=("Enspelled Weapon (Level 4): CME4", "Vorpal Greatsword", "Illusionist's Bracers", "Action Surge", "Great Weapon Fighting", "Great Weapon Master", "Weapon Mastery: Graze", "War Magic", "Booming Blade", "concentration", "3 attunements"),
        notes=(
            "Item-ceiling branch with exactly three attunements: Enspelled Weapon, Vorpal Greatsword, and Illusionist's Bracers.",
            "The ordinary EK row remains PHB 2024 True Strike; Booming Blade is used only for this non-PHB item-ceiling case.",
            "GWM damage applies to Attack-action hits only, not the Bracers bonus-action Booming Blade.",
            "Only Booming Blade's on-hit thunder damage is counted; target movement damage is excluded.",
            "Vorpal +30 is modeled only on a natural d20 roll of 20 because the target cannot be beheaded.",
            "CME and Booming Blade dice are included in the broad GWF dice-floor benchmark; this is table-sensitive.",
            "XDMG Enspelled Weapon binds a spell of its listed level, so this legal ceiling uses the level-4 variant and base CME4 rather than an illegal upcast CME8.",
            "The Enspelled Weapon has 6 charges and regains 1d6 charges at dawn; one CME can persist across later turns while concentration holds.",
        ),
        option_name="Eldritch Knight 20 Greatsword GWM",
        variant="item_ceiling",
        execution=_fighter_cme4_item_execution("Illusionist's Bracers Booming Blade"),
    )


@_models_fighter_studied_attacks
def eldritch_knight_vorpal_cme4_bracers_booming_blade_paralyzed_20() -> DamageRoutine:
    base = eldritch_knight_vorpal_cme4_bracers_booming_blade_20()
    return DamageRoutine(
        name="Eldritch Knight 20 Vorpal Greatsword CME4 Bracers Booming Blade Paralyzed",
        level=base.level,
        category=base.category,
        events=tuple(_paralyzed(event) for event in base.events),
        burst_window=base.burst_window,
        recovery=base.recovery,
        range_band=base.range_band,
        setup=f"{base.setup} Target is Paralyzed and all attacks are made within 5 feet.",
        resources=base.resources + ("Paralyzed target",),
        notes=base.notes
        + (
            "Condition-dependent branch: attacks have Advantage and any hit from within 5 feet is a critical hit.",
            "Flat damage is not doubled; all damage dice on the attack are doubled.",
            "Graze miss damage still applies on misses but does not trigger CME, Booming Blade, Vorpal, or GWM.",
        ),
        option_name=base.option_name,
        variant="condition_ceiling",
        execution=_external_condition_execution(base.execution, "Paralyzed"),
    )


def vengeance_paladin_dual_wield_20() -> DamageRoutine:
    return DamageRoutine(
        name="Vengeance Paladin 20 Dual Wield Hunter's Mark Divine Favor",
        level=20,
        category="close_sustained",
        events=(
            AttackEvent(
                name="Dual-wield melee hits, 4 hits, 1d6 + 5 + 1d8 + 1d6 + 1d4",
                count=4,
                attack_bonus=11,
                target_ac=22,
                damage=(
                    _dice(1, 6, "weapon"),
                    _dice(1, 8, "Radiant Strikes"),
                    _dice(1, 6, "Hunter's Mark"),
                    _dice(1, 4, "Divine Favor"),
                ),
                flat_damage=5,
                advantage="advantage",
            ),
        ),
        burst_window="prebuffed",
        recovery="long_rest",
        range_band="5",
        setup="Hunter's Mark and Divine Favor are already active; Vow advantage is active.",
        resources=("Hunter's Mark", "Divine Favor", "Vow of Enmity", "Nick", "Dual Wielder", "Two-Weapon Fighting"),
        notes=(
            "This is a fully prebuffed sustained weapon-rider branch, not a smite nova branch.",
            "Hunter's Mark and Divine Favor require different prior bonus actions; casting or moving the mark removes the Dual Wielder attack that turn.",
            "Soul of Vengeance can add a conditional reaction attack only after the vowed target attacks; it is not assumed in the on-turn floor.",
        ),
        calibration_role="peak_only",
        execution=_execution(
            rounds=(
                _round("precombat", -2, bonus_actions=("Cast Hunter's Mark",)),
                _round("precombat", -1, bonus_actions=("Cast Divine Favor",)),
                _round("combat", 1, actions=("Attack action; Vow of Enmity activates within it",), action_types=("attack",), bonus_actions=("Dual Wielder attack",)),
            ),
            preparation_time="2 prior rounds of bonus-action setup",
            duration="Hunter's Mark up to 1 hour; Divine Favor and Vow up to 1 minute",
            concentration=True,
            resource_uses=(
                _resource("Hunter's Mark slot", "long_rest", available=4, timing="preparation", kind="spell_slot", phase="precombat", round_number=-2, pool="1st-level spell slots"),
                _resource("Divine Favor slot", "long_rest", available=4, timing="preparation", kind="spell_slot", phase="precombat", round_number=-1, pool="1st-level spell slots"),
                _resource("Channel Divinity: Vow of Enmity", "short_rest", available=3),
            ),
            target_access="four weapon attacks require one marked target within 5 feet",
            failure_points=("concentration loss", "target dies or leaves reach", "bonus action needed to move the mark", "precombat setup unavailable"),
        ),
    )


def noble_genies_paladin_cme_20() -> DamageRoutine:
    return DamageRoutine(
        name="Noble Genies Paladin 20 Dual Wield CME5 Divine Favor",
        level=20,
        category="close_sustained",
        vex_sequence_events=(
            VexSequenceEvent(
                name="Prebuffed Noble Genies shortsword Vex and scimitar Nick sequence",
                attack_bonus=11,
                target_ac=22,
                damage=(
                    _dice(1, 6, "weapon"),
                    _dice(1, 8, "Radiant Strikes"),
                    _dice(3, 8, "CME5"),
                    _dice(1, 4, "Divine Favor"),
                ),
                flat_damage=5,
                rounds=(VexSequenceRound(1, ("vex", "vex", "other", "vex")),),
            ),
        ),
        burst_window="prebuffed",
        recovery="long_rest",
        range_band="5",
        setup="CME and Divine Favor are already active.",
        resources=("5th-level slot: CME", "Divine Favor", "concentration", "Nick", "Dual Wielder", "Two-Weapon Fighting"),
        notes=(
            "Close-range concentration branch; lower hit count than full-caster ray/EB CME routines.",
            "CME and Divine Favor spend slots and therefore require different setup turns under the 2024 one-slot-per-turn rule.",
            "The ordered sequence begins with no prior Vex state, uses two shortsword Vex attacks before the scimitar Nick attack, and finishes with the Dual Wielder shortsword attack.",
        ),
        calibration_role="peak_only",
        execution=_execution(
            rounds=(
                _round("precombat", -2, actions=("Cast CME5",), action_types=("magic",)),
                _round("precombat", -1, bonus_actions=("Cast Divine Favor",)),
                _round("combat", 1, actions=("Attack action",), action_types=("attack",), bonus_actions=("Dual Wielder attack",)),
            ),
            preparation_time="2 prior rounds: one action and one bonus action",
            duration="CME up to 10 minutes; Divine Favor up to 1 minute",
            concentration=True,
            resource_uses=(
                _resource("5th-level spell slot: CME", "long_rest", available=2, timing="preparation", kind="spell_slot", phase="precombat", round_number=-2, pool="5th-level spell slots"),
                _resource("1st-level spell slot: Divine Favor", "long_rest", available=4, timing="preparation", kind="spell_slot", phase="precombat", round_number=-1, pool="1st-level spell slots"),
            ),
            target_access="four weapon attacks require one target within 5 feet and inside the 15-foot CME emanation",
            failure_points=("concentration loss", "target outside 5 feet", "precombat setup unavailable"),
        ),
    )


def paladin_gwm_searing_smite_20() -> DamageRoutine:
    trigger = "Greatsword Attack-action hits, 2 attacks, 2d6 GWF + STR + GWM + Radiant Strikes + Spirit Shroud5 + Divine Favor"
    return DamageRoutine(
        name="Paladin 20 Greatsword GWF GWM Spirit Shroud Searing Smite5 Graze",
        level=20,
        category="close_burst",
        events=(
            AttackEvent(
                name=trigger,
                count=2,
                attack_bonus=11,
                target_ac=23,
                damage=(
                    _gwf(2, 6, "greatsword"),
                    _gwf(1, 8, "Radiant Strikes"),
                    _gwf(2, 8, "Spirit Shroud5"),
                    _gwf(1, 4, "Divine Favor"),
                ),
                flat_damage=11,
                miss_damage=5,
            ),
        ),
        first_hit_rider_events=(
            FirstHitRiderEvent(
                name="5th-level Searing Smite initial 5d6 on the first landed hit",
                trigger_event_names=(trigger,),
                damage=(_gwf(5, 6, "Searing Smite5 initial"),),
            ),
        ),
        burst_window="prebuffed",
        recovery="long_rest",
        range_band="5",
        setup="Spirit Shroud and Divine Favor are already active; 5th-level Searing Smite is cast after the first greatsword hit, so it contributes only if at least one attack hits.",
        resources=(
            "5th-level slot: Spirit Shroud",
            "Divine Favor",
            "5th-level slot: Searing Smite",
            "Great Weapon Fighting",
            "Great Weapon Master",
            "Weapon Mastery: Graze",
            "concentration",
        ),
        notes=(
            "This one-turn burst includes only Searing Smite's immediate 5d6 rider; the guaranteed first burn occurs at the start of the target's next turn and is excluded from this horizon.",
            "If every greatsword attack misses, Searing Smite is not cast and adds no damage.",
            "Graze miss damage does not trigger Searing Smite, Spirit Shroud, Radiant Strikes, or Great Weapon Master.",
            "GWF is modeled with the broad 2024 benchmark reading: eligible attack damage dice of 1-2 count as 3.",
        ),
        option_name="Paladin 20 Greatsword GWM",
        calibration_role="peak_only",
        execution=_execution(
            rounds=(
                _round("precombat", -2, bonus_actions=("Cast Spirit Shroud5",)),
                _round("precombat", -1, bonus_actions=("Cast Divine Favor",)),
                _round("combat", 1, actions=("Attack action",), action_types=("attack",), bonus_actions=("Cast Searing Smite5 after first hit",)),
            ),
            preparation_time="2 prior bonus-action setup rounds",
            duration="Spirit Shroud and Divine Favor up to 1 minute; burst measured for the attack turn only",
            concentration=True,
            resource_uses=(
                _resource("5th-level slot: Spirit Shroud", "long_rest", available=2, timing="preparation", kind="spell_slot", phase="precombat", round_number=-2, pool="5th-level spell slots"),
                _resource("1st-level slot: Divine Favor", "long_rest", available=4, timing="preparation", kind="spell_slot", phase="precombat", round_number=-1, pool="1st-level spell slots"),
                _resource("5th-level slot: Searing Smite", "long_rest", available=2, kind="spell_slot", pool="5th-level spell slots"),
            ),
            target_access="greatsword attacks require a target within 5 feet; Spirit Shroud requires within 10 feet",
            failure_points=("concentration loss", "all attacks miss", "target outside 5 feet", "precombat setup unavailable"),
        ),
    )


def berserker_gwm_20() -> DamageRoutine:
    return DamageRoutine(
        name="Berserker Barbarian 20 GWM Graze Brutal Strike Cold Start",
        level=20,
        category="close_sustained",
        events=(
            AttackEvent(
                name="Reckless greatsword Attack-action hit, 2d6 + STR + Rage + GWM",
                count=1,
                attack_bonus=13,
                target_ac=22,
                damage=(_dice(2, 6, "weapon"),),
                flat_damage=17,
                advantage="advantage",
                miss_damage=7,
                natural_20_flat_damage=25,
            ),
            AttackEvent(
                name="Brutal Strike greatsword hit, 2d6 + 2d10 + STR + Rage + GWM",
                count=1,
                attack_bonus=13,
                target_ac=22,
                damage=(_dice(2, 6, "weapon"), _dice(2, 10, "Brutal Strike")),
                flat_damage=17,
                advantage="normal",
                miss_damage=7,
                natural_20_flat_damage=25,
            ),
        ),
        first_hit_rider_events=(
            FirstHitRiderEvent(
                name="Frenzy 4d6 on the first Strength-based hit of the turn",
                trigger_event_names=(
                    "Reckless greatsword Attack-action hit, 2d6 + STR + Rage + GWM",
                    "Brutal Strike greatsword hit, 2d6 + 2d10 + STR + Rage + GWM",
                ),
                damage=(_dice(4, 6, "Frenzy"),),
            ),
        ),
        burst_window="sustained",
        recovery="short_rest",
        range_band="5",
        setup="Rage is activated as the bonus action; Reckless Attack is used and one Attack-action attack gives up Advantage for Brutal Strike.",
        resources=(
            "Rage",
            "Reckless Attack",
            "Brutal Strike",
            "Great Weapon Master",
            "Weapon Mastery: Graze",
            "Boon of Irresistible Offense",
        ),
        notes=(
            "Frenzy is a first-hit rider and is not multiplied by the two-attack count.",
            "GWM damage applies to Attack-action hits.",
            "Graze miss damage is modeled as Strength modifier only; Rage, GWM, and Frenzy are not added to Graze.",
            "One Attack-action attack gives up all Advantage from Reckless Attack to add Improved Brutal Strike's 2d10 rider.",
            "Boon of Irresistible Offense adds the current Strength score, 25, on a natural 20.",
            "Hew is unavailable because the cold-start turn's Bonus Action activates Rage; Retaliation is an excluded conditional Reaction branch.",
            "One of six Rage uses is spent; one use returns on a Short Rest and all uses return on a Long Rest.",
        ),
        execution=_execution(
            rounds=(
                _round("combat", 1, actions=("Attack action with Reckless Attack",), action_types=("attack",), bonus_actions=("Activate Rage",)),
            ),
            duration="Rage up to 10 minutes; one repeatable attack turn modeled",
            resource_uses=(
                _resource("Rage", "encounter_low_cost", available=6, timing="setup"),
            ),
            target_access="both greatsword attacks require a target within 5 feet",
            failure_points=("target outside 5 feet", "Rage ends", "Reckless Attack exposes the Barbarian to Advantage"),
        ),
    )


def hunter_ranger_dual_wield_20() -> DamageRoutine:
    attack_name = "Advantaged Vex-shortsword/Nick-scimitar dual-wield hits"
    return DamageRoutine(
        name="Hunter Ranger 20 Dual Wield Hunter's Mark",
        level=20,
        category="close_sustained",
        events=(
            AttackEvent(
                name=attack_name,
                count=4,
                attack_bonus=11,
                target_ac=22,
                damage=(_dice(1, 6, "shortsword or scimitar"), _dice(1, 10, "Hunter's Mark")),
                flat_damage=5,
                advantage="advantage",
            ),
        ),
        first_hit_rider_events=(
            FirstHitRiderEvent(
                name="Hunter Colossus Slayer 1d8 on the first hit against a wounded target",
                trigger_event_names=(attack_name,),
                damage=(_dice(1, 8, "Colossus Slayer"),),
            ),
        ),
        burst_window="prebuffed",
        recovery="long_rest",
        range_band="5",
        setup="Hunter's Mark is active.",
        resources=("Favored Enemy Hunter's Mark", "Shortsword Vex mastery", "Scimitar Nick mastery", "Dual Wielder feat", "Two-Weapon Fighting style", "Precise Hunter", "Foe Slayer", "Colossus Slayer"),
        notes=(
            "This Hunter subclass row includes the level-17 Advantage, level-20 d10 mark, and Colossus Slayer against a wounded target.",
            "Precise Hunter, not Vex, supplies Advantage to all four attacks; the legal steady sequence is Vex shortsword > Vex shortsword > Nick scimitar > Dual Wielder shortsword.",
            "Two-Weapon Fighting adds Dexterity to both Light-property extra attacks; Dual Wielder, both mastery choices, the Fighting Style, Concentration, and the Bonus Action are all attributed to this route.",
            "Casting or moving Hunter's Mark consumes the bonus action and removes the Dual Wielder attack that turn.",
        ),
        option_name="Hunter Ranger 20 Dual Wield",
        calibration_role="peak_only",
        execution=_execution(
            rounds=(
                _round("precombat", -1, bonus_actions=("Cast Hunter's Mark with Favored Enemy",)),
                _round(
                    "combat",
                    1,
                    actions=("Attack with Vex shortsword and Nick scimitar",),
                    action_types=("attack",),
                    bonus_actions=("Dual Wielder shortsword attack",),
                    movement="reach and remain within 5 feet of the marked target",
                    notes=("Order: Vex shortsword > Vex shortsword > Nick scimitar > Dual Wielder shortsword.",),
                ),
            ),
            preparation_time="1 prior Bonus Action to cast Hunter's Mark on an already-wounded visible target; Two-Weapon Fighting, Dual Wielder, shortsword Vex, and scimitar Nick selected and both weapons acquired",
            duration="Hunter's Mark up to 1 hour; one steady attack turn modeled",
            concentration=True,
            resource_uses=(
                _resource("Favored Enemy free Hunter's Mark", "long_rest", available=6, timing="preparation", phase="precombat", round_number=-1, pool="Favored Enemy free casts"),
            ),
            target_access="the already-wounded target is visible within 90 feet for the prior mark and remains within 5 feet for all four melee attacks",
            failure_points=("incapacitation or starting another Concentration effect ends Hunter's Mark", "target is not wounded", "target dies or leaves reach", "bonus action needed to move the mark", "precombat marking without initiative is unavailable"),
        ),
    )


def warlock_eldritch_blast_hex_20() -> DamageRoutine:
    return DamageRoutine(
        name="Warlock 20 Eldritch Blast Hex",
        level=20,
        category="ranged_sustained",
        events=(
            AttackEvent(
                name="Eldritch Blast, 4 beams, 1d10 + 5 + 1d6",
                count=4,
                attack_bonus=11,
                target_ac=22,
                damage=(_dice(1, 10, "Eldritch Blast"), _dice(1, 6, "Hex")),
                flat_damage=5,
            ),
        ),
        burst_window="cold_start",
        recovery="short_rest",
        range_band="ranged 90-foot Hex setup, 120-foot attack range",
        setup="Hex is cast as the bonus action in the same turn as Eldritch Blast.",
        resources=("1 level-5 Pact Magic slot", "Concentration", "Agonizing Blast invocation: Eldritch Blast"),
        notes=(
            "Cold start pays the Hex Bonus Action on the same turn as the four-beam Magic action.",
            "The slot returns on a Short or Long Rest; Magical Cunning/Eldritch Master needs 1 minute and is not an in-combat refund.",
            "No Repelling Blast, subclass feature, magic item, or second Agonizing Blast selection is included.",
        ),
        option_name="Warlock 20 Eldritch Blast Hex",
        execution=_execution(
            rounds=(
                _round("combat", 1, actions=("Cast Eldritch Blast",), action_types=("magic",), bonus_actions=("Cast Hex",)),
            ),
            duration="Hex up to 24 hours from a 5th-level Pact Magic slot; one attack turn modeled",
            concentration=True,
            resource_uses=(
                _resource("Pact Magic slot: Hex", "short_rest", available=4, kind="spell_slot"),
            ),
            preparation_time="Eldritch Blast selected as a Warlock cantrip and Agonizing Blast selected for it; no precombat action",
            target_access="the marked target must start visible within Hex's 90-foot range and remain within 120 feet for all beams",
            failure_points=("concentration loss", "target dies", "attack misses", "bonus action needed to move Hex"),
        ),
    )


def warlock_eldritch_blast_hex_bracers_20() -> DamageRoutine:
    return DamageRoutine(
        name="Warlock 20 Eldritch Blast Hex Bracers",
        level=20,
        category="ranged_sustained",
        events=(
            AttackEvent(
                name="Eldritch Blast action plus Illusionist's Bracers bonus action, 8 beams, 1d10 + 5 + 1d6",
                count=8,
                attack_bonus=11,
                target_ac=22,
                damage=(_dice(1, 10, "Eldritch Blast"), _dice(1, 6, "Hex")),
                flat_damage=5,
            ),
        ),
        burst_window="prebuffed",
        recovery="short_rest",
        range_band="ranged 90-foot Hex setup, 120-foot attack range",
        setup="Hex is active; Illusionist's Bracers repeat Eldritch Blast as a bonus action.",
        resources=("Hex", "concentration", "Agonizing Blast", "Illusionist's Bracers"),
        notes=(
            "Item-ceiling sustained branch; not part of default Warlock DPR ranking.",
            "Illusionist's Bracers is a specific attuned very rare item and consumes the combat Bonus Action; Hex must already be active on the same target.",
            "Agonizing Blast is selected for Eldritch Blast; no other invocation, subclass, or item rider is included.",
        ),
        option_name="Warlock 20 Eldritch Blast Hex",
        variant="item_ceiling",
        execution=_execution(
            rounds=(
                _round("precombat", -1, bonus_actions=("Cast Hex",)),
                _round("combat", 1, actions=("Cast Eldritch Blast",), action_types=("magic",), bonus_actions=("Illusionist's Bracers Eldritch Blast",)),
            ),
            preparation_time="1 prior Bonus Action to cast Hex on the same visible target within 90 feet; Illusionist's Bracers acquired and attuned",
            duration="Hex up to 24 hours; one doubled-cantrip turn modeled",
            concentration=True,
            resource_uses=(
                _resource("Pact Magic slot: Hex", "short_rest", available=4, timing="preparation", kind="spell_slot", phase="precombat", round_number=-1),
            ),
            target_access="the same target was visible within Hex's 90-foot range before initiative and remains within 120 feet for all eight beams",
            failure_points=(
                "specific magic item unavailable",
                "precombat marking of the same target is unavailable",
                "concentration loss",
                "target dies",
                "attack misses",
            ),
        ),
    )


def light_cleric_fireball_9() -> DamageRoutine:
    return DamageRoutine(
        name="Light Cleric 9 Fireball",
        level=9,
        category="ranged_aoe",
        save_events=(
            SaveEvent(
                name="3rd-level Fireball, 8d6, Dex half, 3 targets",
                count=1,
                save_dc=17,
                save_bonus=2,
                target_count=3,
                damage=(_dice(8, 6, "Fireball", crit_doubles=False),),
                on_success="half",
                save_ability="dex",
            ),
        ),
        burst_window="cold_start",
        recovery="long_rest",
        range_band="150",
        setup="Fireball is cast in the burst turn.",
        resources=("3rd-level slot",),
        notes=("Uses the ranged AoE default of three meaningful targets.",),
        execution=_execution(
            rounds=(
                _round("combat", 1, actions=("Cast Fireball3",), action_types=("magic",)),
            ),
            resource_uses=(
                _resource("3rd-level spell slot", "long_rest", available=3, kind="spell_slot"),
            ),
            target_access="three meaningful targets fit in a 20-foot-radius sphere within 150 feet",
            failure_points=("targets spread out", "fire resistance or immunity", "Dexterity saves"),
        ),
    )


def druid_conjure_woodland_beings_13() -> DamageRoutine:
    return DamageRoutine(
        name="Druid 13 Conjure Woodland Beings Movement",
        level=13,
        category="close_aoe",
        save_events=(
            SaveEvent(
                name="Conjure Woodland Beings, 5d8, Wis half, 2 targets",
                count=1,
                save_dc=18,
                save_bonus=6,
                target_count=2,
                damage=(_dice(5, 8, "CWB", crit_doubles=False),),
                on_success="half",
                save_ability="wis",
            ),
        ),
        burst_window="cold_start",
        recovery="long_rest",
        range_band="close 10-foot emanation",
        setup="CWB is cast and the Druid moves the new emanation through two targets in the same turn.",
        resources=("4th-level slot", "concentration", "movement access"),
        notes=(
            "This conservative cold-start line counts one Druid-turn entry trigger per target.",
            "A separate end-of-target-turn trigger is position-dependent and is not silently doubled here.",
        ),
        execution=_execution(
            rounds=(
                _round("combat", 1, actions=("Cast Conjure Woodland Beings4",), action_types=("magic",), movement="move the 10-foot emanation through two targets"),
            ),
            preparation_time="Conjure Woodland Beings prepared during the preceding Long Rest",
            duration="up to 10 minutes",
            concentration=True,
            resource_uses=(
                _resource("4th-level spell slot", "long_rest", available=3, kind="spell_slot"),
            ),
            target_access="two visible targets must fit a movement path that brings the 10-foot emanation into their spaces without duplicate same-turn triggers",
            failure_points=("concentration loss", "insufficient movement or positioning", "Wisdom saves"),
        ),
        option_name="Druid",
    )


def _combat_start_version(
    base: DamageRoutine,
    *,
    name: str,
    events_round: int,
    rounds: tuple[ActionRound, ...],
    combat_setup_rounds: int,
    resource_uses: tuple[ResourceUse, ...],
    target_access: str,
    failure_points: tuple[str, ...],
) -> DamageRoutine:
    """Move a documented prebuffed peak into an explicit in-combat horizon."""

    return replace(
        base,
        name=name,
        events=tuple(replace(event, round_number=events_round) for event in base.events),
        vex_events=tuple(replace(event, round_number=events_round) for event in base.vex_events),
        save_events=tuple(replace(event, round_number=events_round) for event in base.save_events),
        direct_events=tuple(replace(event, round_number=events_round) for event in base.direct_events),
        conditional_events=tuple(replace(event, round_number=events_round) for event in base.conditional_events),
        first_hit_rider_events=tuple(replace(event, round_number=events_round) for event in base.first_hit_rider_events),
        hit_pool_events=tuple(replace(event, round_number=events_round) for event in base.hit_pool_events),
        miss_reroll_events=tuple(replace(event, round_number=events_round) for event in base.miss_reroll_events),
        burst_window="setup_amortized",
        setup="No precombat setup is assumed; setup and payoff are itemized by combat round.",
        calibration_role="primary",
        execution=_execution(
            rounds=rounds,
            combat_setup_rounds=combat_setup_rounds,
            damage_rounds=events_round,
            preparation_time="none; setup begins after initiative",
            duration=base.execution.duration,
            concentration=base.execution.concentration,
            resource_uses=resource_uses,
            target_access=target_access,
            failure_points=failure_points,
        ),
        notes=base.notes + (f"Cold-start score is amortized across {events_round} combat rounds.",),
    )


def wizard_cme_scorching_ray_cold_start_20() -> DamageRoutine:
    base = wizard_cme_scorching_ray_20()
    return _combat_start_version(
        base,
        name="Wizard 20 CME9 + Scorching Ray8 Cold Start",
        events_round=2,
        rounds=(
            _round("combat", 1, actions=("Cast CME9",), action_types=("magic",)),
            _round("combat", 2, actions=("Cast Scorching Ray8",), action_types=("magic",)),
        ),
        combat_setup_rounds=1,
        resource_uses=(
            _resource("9th-level spell slot", "long_rest", available=1, timing="setup", kind="spell_slot", round_number=1, pool="9th-level spell slots"),
            _resource("8th-level spell slot", "long_rest", available=1, kind="spell_slot", round_number=2, pool="8th-level spell slots"),
        ),
        target_access="the target must be within 15 feet on round 2 and survive the setup round",
        failure_points=(
            "CME is Counterspelled, Dispelled, suppressed, or loses Concentration before the ray turn",
            "the target remains outside the 15-foot Emanation or forces the Wizard away",
            "one or more of the nine separate ray attacks miss",
            "combat ends or every useful target dies before round 2",
            "the unique level-9 or level-8 slot is unavailable or reserved for another caster function",
            "Fire resistance or immunity applies to Scorching Ray and the chosen CME damage type is resisted or immune",
        ),
    )


def _valor_cold_start(base: DamageRoutine, name: str) -> DamageRoutine:
    return _combat_start_version(
        base,
        name=name,
        events_round=2,
        rounds=(
            _round("combat", 1, actions=("Cast CME8",), action_types=("magic",)),
            _round(
                "combat",
                2,
                actions=("Cast Scorching Ray7", "Valor Attack action: Eldritch Blast replacement plus weapon attacks"),
                action_types=("magic", "attack"),
                bonus_actions=("Battle Magic weapon attack",),
                extra_action_sources=("Action Surge",),
                extra_action_allowed_types=(("attack", "other"),),
                notes=("Order Eldritch Blast before the shortbow hit when using the Vex branch.",),
            ),
        ),
        combat_setup_rounds=1,
        resource_uses=(
            _resource("8th-level spell slot", "long_rest", timing="setup", kind="spell_slot", round_number=1),
            _resource("7th-level spell slot", "long_rest", kind="spell_slot", round_number=2),
            _resource("Action Surge", "short_rest", round_number=2),
        ),
        target_access="the target must enter and remain in the 15-foot CME emanation for the round-2 spell and weapon sequence",
        failure_points=("concentration loss", "target outside the emanation", "attack misses", "combat ends before round 2"),
    )


def valor_bard_longbow_cold_start_20() -> DamageRoutine:
    return _valor_cold_start(
        valor_bard_warlock_fighter_turret_longbow_20(),
        "Valor Bard16 Warlock2 Fighter2 CME Turret Longbow Cold Start",
    )


def valor_bard_shortbow_cold_start_20() -> DamageRoutine:
    return _valor_cold_start(
        valor_bard_warlock_fighter_turret_shortbow_20(),
        "Valor Bard16 Warlock2 Fighter2 CME Turret Shortbow Vex Cold Start",
    )


def valor_bard_dual_scimitar_cold_start_20() -> DamageRoutine:
    return _valor_cold_start(
        valor_bard_warlock_fighter_turret_dual_scimitar_20(),
        "Valor Bard16 Warlock2 Fighter2 CME Turret Dual Scimitar Cold Start",
    )


@_models_fighter_studied_attacks
def eldritch_knight_cme_true_strike_cold_start_20() -> DamageRoutine:
    base = eldritch_knight_polearm_gwf_cme_true_strike_20()
    cold_start = _combat_start_version(
        base,
        name="Eldritch Knight 20 Polearm CME4 True Strike Cold Start",
        events_round=2,
        rounds=(
            _round(
                "combat",
                1,
                actions=("Cast CME4", "Attack action"),
                action_types=("magic", "attack"),
                bonus_actions=("Polearm Master attack",),
                extra_action_sources=("Action Surge",),
                extra_action_allowed_types=(("attack", "other"),),
            ),
            _round(
                "combat",
                2,
                actions=("Attack action",),
                action_types=("attack",),
                bonus_actions=("Polearm Master attack",),
            ),
        ),
        combat_setup_rounds=1,
        resource_uses=(
            _resource("4th-level spell slot", "long_rest", timing="setup", kind="spell_slot", round_number=1),
            _resource("Action Surge", "short_rest", available=2, round_number=1),
        ),
        target_access="a target must be within 5 feet in both rounds; later attacks can move to another reachable target",
        failure_points=("concentration loss", "target outside 5 feet", "attack misses", "combat ends before round 2"),
    )
    greatsword, true_strike, glaive, polearm_master = base.events
    events = []
    for round_number in (1, 2):
        events.extend(
            (
                replace(
                    greatsword,
                    name=f"Round {round_number} Greatsword Attack-action hits, 2 attacks",
                    count=2,
                    round_number=round_number,
                ),
                replace(
                    true_strike,
                    name=f"Round {round_number} Greatsword True Strike replacement",
                    count=1,
                    round_number=round_number,
                ),
                replace(
                    glaive,
                    name=f"Round {round_number} Glaive final Attack-action hit",
                    count=1,
                    round_number=round_number,
                ),
                replace(
                    polearm_master,
                    name=f"Round {round_number} Polearm Master bonus attack",
                    count=1,
                    round_number=round_number,
                ),
            )
        )
    return replace(
        cold_start,
        events=tuple(events),
        notes=cold_start.notes
        + (
            "Action Surge is spent in round 1 after CME4, so both modeled rounds contain one four-attack Attack action and one Polearm Master bonus attack.",
        ),
    )


def vengeance_paladin_dual_wield_cold_start_20() -> DamageRoutine:
    def event(round_number: int, count: int, *, divine_favor: bool) -> AttackEvent:
        dice = [_dice(1, 6, "weapon"), _dice(1, 8, "Radiant Strikes"), _dice(1, 6, "Hunter's Mark")]
        if divine_favor:
            dice.append(_dice(1, 4, "Divine Favor"))
        return AttackEvent(
            name=f"Round {round_number} Vengeance dual-wield hits",
            count=count,
            attack_bonus=11,
            target_ac=22,
            damage=tuple(dice),
            flat_damage=5,
            advantage="advantage",
            round_number=round_number,
        )

    return DamageRoutine(
        name="Vengeance Paladin 20 Dual Wield Cold Start (3 Rounds)",
        level=20,
        category="close_sustained",
        events=(event(1, 3, divine_favor=False), event(2, 3, divine_favor=True), event(3, 4, divine_favor=True)),
        burst_window="setup_amortized",
        recovery="long_rest",
        range_band="5",
        setup="Round 1 marks and activates Vow inside the Attack action; round 2 adds Divine Favor; round 3 reaches the four-hit steady state.",
        resources=("Hunter's Mark", "Divine Favor", "Vow of Enmity", "Nick", "Dual Wielder", "Two-Weapon Fighting"),
        notes=(
            "Bonus-action setup removes the Dual Wielder attack in rounds 1 and 2.",
            "Soul of Vengeance is an opponent-action reaction branch and is excluded from this on-turn average.",
        ),
        option_name="Vengeance Paladin 20 Dual Wield",
        execution=_execution(
            rounds=(
                _round("combat", 1, actions=("Attack action; activate Vow of Enmity",), action_types=("attack",), bonus_actions=("Cast Hunter's Mark",)),
                _round("combat", 2, actions=("Attack action",), action_types=("attack",), bonus_actions=("Cast Divine Favor",)),
                _round("combat", 3, actions=("Attack action",), action_types=("attack",), bonus_actions=("Dual Wielder attack",)),
            ),
            combat_setup_rounds=2,
            damage_rounds=3,
            preparation_time="none; both bonus-action spells are cast after initiative",
            duration="Hunter's Mark up to 1 hour; Divine Favor and Vow up to 1 minute",
            concentration=True,
            resource_uses=(
                _resource("1st-level slot: Hunter's Mark", "long_rest", available=4, timing="setup", kind="spell_slot", round_number=1, pool="1st-level spell slots"),
                _resource("1st-level slot: Divine Favor", "long_rest", available=4, timing="setup", kind="spell_slot", round_number=2, pool="1st-level spell slots"),
                _resource("Channel Divinity: Vow of Enmity", "short_rest", available=3, timing="setup", round_number=1),
            ),
            target_access="one marked target must remain within 5 feet for all three rounds",
            failure_points=("concentration loss", "target dies or leaves reach", "bonus action needed to move the mark", "combat ends early"),
        ),
    )


def noble_genies_paladin_cme_cold_start_20() -> DamageRoutine:
    return DamageRoutine(
        name="Noble Genies Paladin 20 CME5 Divine Favor Cold Start (3 Rounds)",
        level=20,
        category="close_sustained",
        vex_sequence_events=(
            VexSequenceEvent(
                name="Cold-start Noble Genies shortsword Vex and scimitar Nick sequence",
                attack_bonus=11,
                target_ac=22,
                damage=(
                    _dice(1, 6, "weapon"),
                    _dice(1, 8, "Radiant Strikes"),
                    _dice(3, 8, "CME5"),
                    _dice(1, 4, "Divine Favor"),
                ),
                flat_damage=5,
                rounds=(
                    VexSequenceRound(2, ("vex", "other", "vex")),
                    VexSequenceRound(3, ("vex", "vex", "other", "vex")),
                ),
            ),
        ),
        burst_window="setup_amortized",
        recovery="long_rest",
        range_band="5",
        setup="Round 1 casts CME; round 2 casts Divine Favor and makes three attacks; round 3 reaches four attacks.",
        resources=("5th-level slot: CME", "Divine Favor", "concentration", "Nick", "Dual Wielder", "Two-Weapon Fighting"),
        notes=(
            "The one-slot-per-turn rule prevents CME and Divine Favor from sharing round 1.",
            "Round 2 orders Vex-Nick-Vex to preserve a legal Vex state for round 3; round 3 then uses Vex-Vex-Nick-Vex, with the exact carried-state probability rather than assumed Advantage.",
        ),
        option_name="Noble Genies Paladin 20 Dual Wield",
        execution=_execution(
            rounds=(
                _round("combat", 1, actions=("Cast CME5",), action_types=("magic",)),
                _round("combat", 2, actions=("Attack action",), action_types=("attack",), bonus_actions=("Cast Divine Favor",)),
                _round("combat", 3, actions=("Attack action",), action_types=("attack",), bonus_actions=("Dual Wielder attack",)),
            ),
            combat_setup_rounds=2,
            damage_rounds=3,
            preparation_time="none; setup begins after initiative",
            duration="CME up to 10 minutes; Divine Favor up to 1 minute",
            concentration=True,
            resource_uses=(
                _resource("5th-level slot: CME", "long_rest", available=2, timing="setup", kind="spell_slot", round_number=1, pool="5th-level spell slots"),
                _resource("1st-level slot: Divine Favor", "long_rest", available=4, timing="setup", kind="spell_slot", round_number=2, pool="1st-level spell slots"),
            ),
            target_access="one target must remain within 5 feet and inside the CME emanation through round 3",
            failure_points=("concentration loss", "target outside 5 feet", "combat ends early"),
        ),
    )


def paladin_gwm_searing_smite_cold_start_20() -> DamageRoutine:
    def event(round_number: int, *, divine_favor: bool) -> AttackEvent:
        dice = [_gwf(2, 6, "greatsword"), _gwf(1, 8, "Radiant Strikes"), _gwf(2, 8, "Spirit Shroud5")]
        if divine_favor:
            dice.append(_gwf(1, 4, "Divine Favor"))
        return AttackEvent(
            name=f"Round {round_number} Paladin greatsword hits",
            count=2,
            attack_bonus=11,
            target_ac=23,
            damage=tuple(dice),
            flat_damage=11,
            miss_damage=5,
            round_number=round_number,
        )

    round3_name = "Round 3 Paladin greatsword hits"
    return DamageRoutine(
        name="Paladin 20 Spirit Shroud Divine Favor Searing Smite Cold Start (3 Rounds)",
        level=20,
        category="close_burst",
        events=(event(1, divine_favor=False), event(2, divine_favor=True), event(3, divine_favor=True)),
        first_hit_rider_events=(
            FirstHitRiderEvent(
                name="Round 3 Searing Smite5 immediate rider",
                trigger_event_names=(round3_name,),
                damage=(_gwf(5, 6, "Searing Smite5 immediate"),),
                round_number=3,
            ),
        ),
        burst_window="setup_amortized",
        recovery="long_rest",
        range_band="5",
        setup="Round 1 casts Spirit Shroud and attacks; round 2 adds Divine Favor; round 3 spends Searing Smite after the first hit.",
        resources=("5th-level slot: Spirit Shroud", "Divine Favor", "5th-level slot: Searing Smite", "Great Weapon Master", "Graze"),
        notes=(
            "The score averages three legal turns rather than treating the round-3 state as a cold-start turn.",
            "Only the immediate Searing Smite packet is in the own-turn score; its first target-turn packet is a separate initiative-dependent full-round branch.",
        ),
        option_name="Paladin 20 Greatsword GWM",
        execution=_execution(
            rounds=(
                _round("combat", 1, actions=("Attack action",), action_types=("attack",), bonus_actions=("Cast Spirit Shroud5",)),
                _round("combat", 2, actions=("Attack action",), action_types=("attack",), bonus_actions=("Cast Divine Favor",)),
                _round("combat", 3, actions=("Attack action",), action_types=("attack",), bonus_actions=("Cast Searing Smite5 after first hit",)),
            ),
            combat_setup_rounds=2,
            damage_rounds=3,
            preparation_time="none; setup begins after initiative",
            duration="Spirit Shroud and Divine Favor up to 1 minute; three own turns modeled",
            concentration=True,
            resource_uses=(
                _resource("5th-level slot: Spirit Shroud", "long_rest", available=2, timing="setup", kind="spell_slot", round_number=1, pool="5th-level spell slots"),
                _resource("1st-level slot: Divine Favor", "long_rest", available=4, timing="setup", kind="spell_slot", round_number=2, pool="1st-level spell slots"),
                _resource("5th-level slot: Searing Smite", "long_rest", available=2, kind="spell_slot", round_number=3, pool="5th-level spell slots"),
            ),
            target_access="a target must remain within 5 feet for three turns and within 10 feet for Spirit Shroud",
            failure_points=("concentration loss", "all attacks miss on round 3", "target dies or leaves reach", "combat ends early"),
        ),
    )


def hunter_ranger_dual_wield_cold_start_20() -> DamageRoutine:
    def event(round_number: int, count: int) -> AttackEvent:
        return AttackEvent(
            name=f"Round {round_number} Hunter dual-wield hits",
            count=count,
            attack_bonus=11,
            target_ac=22,
            damage=(_dice(1, 6, "shortsword or scimitar"), _dice(1, 10, "Hunter's Mark")),
            flat_damage=5,
            advantage="advantage",
            round_number=round_number,
        )

    events = (event(1, 3), event(2, 4), event(3, 4))
    riders = tuple(
        FirstHitRiderEvent(
            name=f"Round {round_number} Colossus Slayer",
            trigger_event_names=(f"Round {round_number} Hunter dual-wield hits",),
            damage=(_dice(1, 8, "Colossus Slayer"),),
            round_number=round_number,
        )
        for round_number in (1, 2, 3)
    )
    return DamageRoutine(
        name="Hunter Ranger 20 Dual Wield Hunter's Mark Cold Start (3 Rounds)",
        level=20,
        category="close_sustained",
        events=events,
        first_hit_rider_events=riders,
        burst_window="setup_amortized",
        recovery="long_rest",
        range_band="5",
        setup="Round 1 casts Hunter's Mark and makes three attacks; rounds 2-3 make four attacks.",
        resources=("Favored Enemy Hunter's Mark", "Shortsword Vex mastery", "Scimitar Nick mastery", "Dual Wielder feat", "Two-Weapon Fighting style", "Precise Hunter", "Foe Slayer", "Colossus Slayer"),
        notes=(
            "The marked target is assumed already wounded for Colossus Slayer; this condition is stated rather than hidden.",
            "Precise Hunter supplies Advantage independently of Vex. Round 1 makes Vex > Nick > Vex, while rounds 2-3 make Vex > Vex > Nick > Vex.",
            "Two-Weapon Fighting adds Dexterity to both Light-property extra attacks; Dual Wielder, both mastery choices, the Fighting Style, Concentration, and later Bonus Actions are all attributed to this route.",
            "Casting or moving the mark consumes the bonus action and removes the Dual Wielder attack that turn.",
        ),
        option_name="Hunter Ranger 20 Dual Wield",
        execution=_execution(
            rounds=(
                _round(
                    "combat",
                    1,
                    actions=("Attack with Vex shortsword and Nick scimitar",),
                    action_types=("attack",),
                    bonus_actions=("Cast Hunter's Mark with Favored Enemy",),
                    movement="reach and remain within 5 feet of the marked target",
                    notes=("Order: Vex shortsword > Nick scimitar > Vex shortsword; no Dual Wielder attack because Hunter's Mark uses the Bonus Action.",),
                ),
                _round(
                    "combat",
                    2,
                    actions=("Attack with Vex shortsword and Nick scimitar",),
                    action_types=("attack",),
                    bonus_actions=("Dual Wielder shortsword attack",),
                    movement="reach and remain within 5 feet of the marked target",
                    notes=("Order: Vex shortsword > Vex shortsword > Nick scimitar > Dual Wielder shortsword.",),
                ),
                _round(
                    "combat",
                    3,
                    actions=("Attack with Vex shortsword and Nick scimitar",),
                    action_types=("attack",),
                    bonus_actions=("Dual Wielder shortsword attack",),
                    movement="reach and remain within 5 feet of the marked target",
                    notes=("Order: Vex shortsword > Vex shortsword > Nick scimitar > Dual Wielder shortsword.",),
                ),
            ),
            combat_setup_rounds=1,
            damage_rounds=3,
            preparation_time="no precombat cast; Two-Weapon Fighting, Dual Wielder, shortsword Vex, and scimitar Nick selected and both weapons acquired; Hunter's Mark is cast after initiative",
            duration="Hunter's Mark up to 1 hour; three attack turns modeled",
            concentration=True,
            resource_uses=(
                _resource("Favored Enemy free Hunter's Mark", "long_rest", available=6, timing="setup", round_number=1, pool="Favored Enemy free casts"),
            ),
            target_access="one already-wounded visible target starts within Hunter's Mark's 90-foot range and remains within 5 feet through round 3",
            failure_points=("incapacitation or starting another Concentration effect ends Hunter's Mark", "target is not wounded", "target dies or leaves reach", "mark must be moved with a Bonus Action", "combat ends early"),
        ),
    )
