from __future__ import annotations

from dataclasses import dataclass

from .model import DamageRoutine
from .reference import reference_for


@dataclass(frozen=True)
class AuditIssue:
    severity: str
    message: str


def audit_routine(routine: DamageRoutine) -> tuple[AuditIssue, ...]:
    """Check whether a routine has enough execution data for calibration."""

    issues: list[AuditIssue] = []
    ledger = routine.execution
    if ledger is None:
        return (AuditIssue("error", "missing structured execution ledger"),)

    if ledger.damage_rounds < 1:
        issues.append(AuditIssue("error", "damage_rounds must be at least 1"))
    if ledger.precombat_setup_rounds < 0 or ledger.combat_setup_rounds < 0:
        issues.append(AuditIssue("error", "setup-round counts cannot be negative"))
    if not ledger.preparation_time.strip():
        issues.append(AuditIssue("error", "preparation_time must be stated"))
    if not ledger.duration.strip():
        issues.append(AuditIssue("error", "duration must be stated"))

    seen_rounds: set[tuple[str, int]] = set()
    precombat_rounds: set[int] = set()
    combat_rounds: set[int] = set()
    for round_plan in ledger.rounds:
        key = (round_plan.phase, round_plan.round_number)
        if key in seen_rounds:
            issues.append(AuditIssue("error", f"duplicate action ledger row for {key}"))
        seen_rounds.add(key)
        if round_plan.phase == "precombat":
            precombat_rounds.add(round_plan.round_number)
        else:
            combat_rounds.add(round_plan.round_number)
        if len(round_plan.bonus_actions) > 1:
            issues.append(AuditIssue("error", f"round {key} spends more than one bonus action"))
        if len(round_plan.reactions) > 1:
            issues.append(AuditIssue("error", f"round {key} spends more than one reaction"))
        required_extra_sources = max(0, len(round_plan.actions) - 1)
        if len(round_plan.extra_action_sources) < required_extra_sources:
            issues.append(AuditIssue("error", f"round {key} has extra actions without enough named sources"))
        if len(round_plan.action_types) != len(round_plan.actions):
            issues.append(AuditIssue("error", f"round {key} must type every action"))
        if len(round_plan.extra_action_allowed_types) != required_extra_sources:
            issues.append(AuditIssue("error", f"round {key} must state the allowed action types for every extra action"))
        for offset, allowed_types in enumerate(round_plan.extra_action_allowed_types, start=1):
            if offset < len(round_plan.action_types) and round_plan.action_types[offset] not in allowed_types:
                source = round_plan.extra_action_sources[offset - 1]
                issues.append(
                    AuditIssue(
                        "error",
                        f"round {key} uses {round_plan.action_types[offset]} action through {source}, which does not allow it",
                    )
                )

    if len(precombat_rounds) != ledger.precombat_setup_rounds:
        issues.append(
            AuditIssue(
                "error",
                f"precombat_setup_rounds={ledger.precombat_setup_rounds} but {len(precombat_rounds)} precombat rounds are itemized",
            )
        )
    expected_combat_rounds = set(range(1, ledger.damage_rounds + 1))
    if combat_rounds != expected_combat_rounds:
        issues.append(
            AuditIssue(
                "error",
                f"combat ledger rounds {sorted(combat_rounds)} do not match damage horizon {sorted(expected_combat_rounds)}",
            )
        )
    if ledger.combat_setup_rounds > ledger.damage_rounds:
        issues.append(AuditIssue("error", "combat_setup_rounds cannot exceed the damage horizon"))
    if routine.burst_window == "cold_start" and ledger.precombat_setup_rounds:
        issues.append(AuditIssue("error", "cold_start routine cannot contain precombat setup rounds"))

    if routine.level is not None and routine.category is not None:
        _, target_stats, _ = reference_for(routine.level, routine.category)
        for attack_event in (
            *routine.events,
            *routine.vex_events,
            *routine.vex_sequence_events,
            *routine.first_hit_advantage_events,
        ):
            if attack_event.target_ac != target_stats.median_ac:
                issues.append(
                    AuditIssue(
                        "error",
                        f"attack event {attack_event.name!r} uses AC {attack_event.target_ac:g}; level/category reference AC is {target_stats.median_ac:g}",
                    )
                )
        for save_event in routine.save_events:
            if save_event.save_ability is None:
                issues.append(AuditIssue("error", f"save event {save_event.name!r} does not state its save ability"))
                continue
            expected_bonus = target_stats.median_saves[save_event.save_ability]
            if save_event.save_bonus != expected_bonus:
                issues.append(
                    AuditIssue(
                        "error",
                        f"save event {save_event.name!r} uses {save_event.save_ability} +{save_event.save_bonus:g}; level/category reference is +{expected_bonus:g}",
                    )
                )

    event_groups = (
        routine.events,
        routine.vex_events,
        routine.save_events,
        routine.direct_events,
        routine.conditional_events,
        routine.first_hit_rider_events,
        routine.first_hit_advantage_events,
        routine.hit_pool_events,
        routine.miss_reroll_events,
    )
    for event in (event for group in event_groups for event in group):
        if event.round_number < 1:
            issues.append(AuditIssue("error", f"damage event {event.name!r} has a non-combat round number"))
        if event.round_number > ledger.damage_rounds:
            issues.append(
                AuditIssue(
                    "error",
                    f"damage event {event.name!r} is in round {event.round_number}, beyond the {ledger.damage_rounds}-round horizon",
                )
            )
        if event.round_number not in combat_rounds:
            issues.append(AuditIssue("error", f"damage event {event.name!r} has no matching combat ledger round"))

    for sequence_event in routine.first_hit_advantage_events:
        if sequence_event.count < 1:
            issues.append(
                AuditIssue(
                    "error",
                    f"first-hit Advantage sequence {sequence_event.name!r} has no attacks",
                )
            )
        if not sequence_event.first_hit_rider_name.strip():
            issues.append(
                AuditIssue(
                    "error",
                    f"first-hit Advantage sequence {sequence_event.name!r} has a blank rider name",
                )
            )

    for sequence_event in routine.vex_sequence_events:
        if not sequence_event.rounds:
            issues.append(AuditIssue("error", f"Vex sequence {sequence_event.name!r} has no rounds"))
            continue
        profile_names = tuple(profile.name for profile in sequence_event.attack_profiles)
        if sequence_event.attack_profiles:
            if any(not name.strip() for name in profile_names):
                issues.append(
                    AuditIssue(
                        "error",
                        f"Vex sequence {sequence_event.name!r} has a blank attack profile name",
                    )
                )
            if len(set(profile_names)) != len(profile_names):
                issues.append(
                    AuditIssue(
                        "error",
                        f"Vex sequence {sequence_event.name!r} has duplicate attack profile names",
                    )
                )
            invalid_profile_kinds = {
                profile.kind
                for profile in sequence_event.attack_profiles
                if profile.kind not in {"vex", "other"}
            }
            if invalid_profile_kinds:
                issues.append(
                    AuditIssue(
                        "error",
                        f"Vex sequence {sequence_event.name!r} has unknown profile kinds {sorted(invalid_profile_kinds)}",
                    )
                )
            if (
                sequence_event.damage
                or sequence_event.flat_damage
                or sequence_event.natural_20_flat_damage
            ):
                issues.append(
                    AuditIssue(
                        "error",
                        f"Vex sequence {sequence_event.name!r} mixes heterogeneous attack profiles with shared damage",
                    )
                )
            valid_attack_tokens = set(profile_names)
        else:
            valid_attack_tokens = {"vex", "other"}
        rider = sequence_event.first_hit_rider
        if rider is not None:
            if not rider.name.strip():
                issues.append(
                    AuditIssue(
                        "error",
                        f"Vex sequence {sequence_event.name!r} has a blank first-hit rider name",
                    )
                )
            if not rider.damage and not rider.flat_damage:
                issues.append(
                    AuditIssue(
                        "error",
                        f"Vex sequence {sequence_event.name!r} first-hit rider {rider.name!r} has no damage",
                    )
                )
            if rider.eligibility not in {"any_hit", "advantaged_hit"}:
                issues.append(
                    AuditIssue(
                        "error",
                        f"Vex sequence {sequence_event.name!r} first-hit rider {rider.name!r} has unknown eligibility {rider.eligibility!r}",
                    )
                )
        sequence_rounds: set[int] = set()
        previous_round_number: int | None = None
        for round_plan in sequence_event.rounds:
            round_number = round_plan.round_number
            if previous_round_number is not None and round_number <= previous_round_number:
                issues.append(
                    AuditIssue(
                        "error",
                        f"Vex sequence {sequence_event.name!r} round numbers must be strictly increasing; got {round_number} after {previous_round_number}",
                    )
                )
            previous_round_number = round_number
            if round_number in sequence_rounds:
                issues.append(
                    AuditIssue(
                        "error",
                        f"Vex sequence {sequence_event.name!r} repeats round {round_number}",
                    )
                )
            sequence_rounds.add(round_number)
            if round_number < 1:
                issues.append(
                    AuditIssue(
                        "error",
                        f"Vex sequence {sequence_event.name!r} has a non-combat round number",
                    )
                )
            elif round_number > ledger.damage_rounds:
                issues.append(
                    AuditIssue(
                        "error",
                        f"Vex sequence {sequence_event.name!r} round {round_number} exceeds the {ledger.damage_rounds}-round horizon",
                    )
                )
            elif round_number not in combat_rounds:
                issues.append(
                    AuditIssue(
                        "error",
                        f"Vex sequence {sequence_event.name!r} round {round_number} has no matching combat ledger row",
                    )
                )
            no_vex = round_plan.sequence_without_vex
            with_vex = round_plan.sequence_with_vex or no_vex
            if not no_vex:
                issues.append(
                    AuditIssue(
                        "error",
                        f"Vex sequence {sequence_event.name!r} round {round_number} has no attacks",
                    )
                )
            if len(no_vex) != len(with_vex):
                issues.append(
                    AuditIssue(
                        "error",
                        f"Vex sequence {sequence_event.name!r} round {round_number} changes attack count by state",
                    )
                )
            elif sorted(no_vex) != sorted(with_vex):
                issues.append(
                    AuditIssue(
                        "error",
                        f"Vex sequence {sequence_event.name!r} round {round_number} changes the attack-profile multiset by state; adaptive patterns may only reorder the same attacks",
                    )
                )
            invalid_kinds = set((*no_vex, *with_vex)) - valid_attack_tokens
            if invalid_kinds:
                issues.append(
                    AuditIssue(
                        "error",
                        f"Vex sequence {sequence_event.name!r} round {round_number} has unknown attack kinds {sorted(invalid_kinds)}",
                    )
                )

    attack_events_by_name: dict[str, object] = {}
    for attack_event in routine.events:
        if attack_event.name in attack_events_by_name:
            issues.append(AuditIssue("error", f"duplicate attack event name {attack_event.name!r}"))
        attack_events_by_name[attack_event.name] = attack_event

    if len(routine.miss_advantage_sequence_events) > 1:
        issues.append(
            AuditIssue(
                "error",
                "miss-Advantage modeling currently supports one sequence per routine",
            )
        )
    for sequence_event in routine.miss_advantage_sequence_events:
        if not sequence_event.name.strip():
            issues.append(AuditIssue("error", "miss-Advantage sequence has a blank name"))
        if not sequence_event.trigger_event_names:
            issues.append(
                AuditIssue(
                    "error",
                    f"miss-Advantage sequence {sequence_event.name!r} has no attacks",
                )
            )
            continue
        if len(set(sequence_event.trigger_event_names)) != len(
            sequence_event.trigger_event_names
        ):
            issues.append(
                AuditIssue(
                    "error",
                    f"miss-Advantage sequence {sequence_event.name!r} repeats an attack group",
                )
            )
        sequence_attacks = []
        for trigger_name in sequence_event.trigger_event_names:
            trigger = attack_events_by_name.get(trigger_name)
            if trigger is None:
                issues.append(
                    AuditIssue(
                        "error",
                        f"miss-Advantage sequence {sequence_event.name!r} references missing attack {trigger_name!r}",
                    )
                )
            else:
                sequence_attacks.append(trigger)
        if sequence_attacks:
            target_acs = {attack.target_ac for attack in sequence_attacks}
            if len(target_acs) > 1:
                issues.append(
                    AuditIssue(
                        "error",
                        f"miss-Advantage sequence {sequence_event.name!r} mixes target ACs; all attacks must target the same creature",
                    )
                )
            previous_round = sequence_attacks[0].round_number
            for attack in sequence_attacks[1:]:
                if attack.round_number < previous_round:
                    issues.append(
                        AuditIssue(
                            "error",
                            f"miss-Advantage sequence {sequence_event.name!r} moves backward from round {previous_round} to {attack.round_number}",
                        )
                    )
                previous_round = attack.round_number

            sequence_names = set(sequence_event.trigger_event_names)
            for dependent in (*routine.conditional_events, *routine.first_hit_rider_events):
                if sequence_names.intersection(dependent.trigger_event_names):
                    issues.append(
                        AuditIssue(
                            "error",
                            f"event {dependent.name!r} depends on a miss-Advantage sequence; this correlated trigger is not modeled",
                        )
                    )
            if len(routine.hit_pool_events) > 1:
                issues.append(
                    AuditIssue(
                        "error",
                        "miss-Advantage modeling currently supports at most one hit-pool event",
                    )
                )
            if len(routine.miss_reroll_events) > 1:
                issues.append(
                    AuditIssue(
                        "error",
                        "miss-Advantage modeling currently supports at most one miss-reroll event",
                    )
                )
            for dependent in (*routine.hit_pool_events, *routine.miss_reroll_events):
                unknown = set(dependent.trigger_event_names) - sequence_names
                if unknown:
                    issues.append(
                        AuditIssue(
                            "error",
                            f"event {dependent.name!r} mixes miss-Advantage and unsequenced attacks {sorted(unknown)}",
                        )
                    )
            if routine.miss_reroll_events:
                reroll = routine.miss_reroll_events[0]
                if reroll.uses != 1:
                    issues.append(
                        AuditIssue(
                            "error",
                            "miss-Advantage modeling supports exactly one miss-reroll use",
                        )
                    )
                if len({attack.round_number for attack in sequence_attacks}) > 1:
                    issues.append(
                        AuditIssue(
                            "error",
                            "a miss-reroll inside a multi-round miss-Advantage sequence is not yet modeled by round",
                        )
                    )
    trigger_groups = (
        routine.conditional_events,
        routine.first_hit_rider_events,
        routine.hit_pool_events,
        routine.miss_reroll_events,
    )
    for triggered_event in (event for group in trigger_groups for event in group):
        for trigger_name in triggered_event.trigger_event_names:
            trigger = attack_events_by_name.get(trigger_name)
            if trigger is None:
                issues.append(AuditIssue("error", f"event {triggered_event.name!r} references missing attack {trigger_name!r}"))
            elif trigger.round_number != triggered_event.round_number:
                issues.append(
                    AuditIssue(
                        "error",
                        f"event {triggered_event.name!r} is in round {triggered_event.round_number} but trigger {trigger_name!r} is in round {trigger.round_number}",
                    )
                )

    for resource in ledger.resource_uses:
        resource_round = (resource.phase, resource.round_number)
        if resource_round not in seen_rounds:
            issues.append(
                AuditIssue(
                    "error",
                    f"resource {resource.name!r} is spent in {resource_round} without a matching action-ledger row",
                )
            )
        if resource.amount <= 0:
            issues.append(AuditIssue("error", f"resource {resource.name!r} has non-positive cost"))
        if resource.available is not None:
            if resource.available <= 0:
                issues.append(AuditIssue("error", f"resource {resource.name!r} has non-positive availability"))
            elif resource.amount > resource.available:
                issues.append(AuditIssue("error", f"resource {resource.name!r} costs more than is available"))

    resource_pools: dict[str, tuple[float, float | None]] = {}
    for resource in ledger.resource_uses:
        pool = resource.pool or resource.name
        spent, available = resource_pools.get(pool, (0.0, resource.available))
        if available is not None and resource.available is not None and available != resource.available:
            issues.append(AuditIssue("error", f"resource pool {pool!r} has inconsistent availability"))
        resource_pools[pool] = (spent + resource.amount, available)
    for pool, (spent, available) in resource_pools.items():
        if available is not None and spent > available:
            issues.append(AuditIssue("error", f"resource pool {pool!r} spends {spent:g} of {available:g} available"))

    slotted_spells_by_turn: dict[tuple[str, int], int] = {}
    for resource in ledger.resource_uses:
        if resource.kind != "spell_slot":
            continue
        key = (resource.phase, resource.round_number)
        slotted_spells_by_turn[key] = slotted_spells_by_turn.get(key, 0) + 1
    for key, count in slotted_spells_by_turn.items():
        if count > 1:
            issues.append(AuditIssue("error", f"turn {key} spends {count} spell slots; 2024 rules allow only one"))

    if not ledger.target_access:
        issues.append(AuditIssue("warning", "target access/range assumptions are not stated"))
    if not ledger.failure_points:
        issues.append(AuditIssue("warning", "failure points/counterplay are not stated"))
    if (
        routine.variant == "default"
        and routine.burst_window == "prebuffed"
        and ledger.precombat_setup_rounds
        and routine.calibration_role != "peak_only"
    ):
        issues.append(AuditIssue("warning", "prebuffed peak has no inferred cold-start value; model a separate round-indexed routine"))
    if routine.calibration_role == "peak_only" and routine.variant != "default":
        issues.append(AuditIssue("warning", "peak_only is redundant on an item/condition ceiling routine"))
    if routine.ex_realized and not routine.ex_impact.strip():
        issues.append(AuditIssue("error", "break-risk realization is asserted without a realized-impact explanation"))
    if routine.ex_impact.strip() and not routine.ex_realized:
        issues.append(AuditIssue("warning", "break-risk impact text exists but ex_realized is false"))
    return tuple(issues)


def audit_routines(routines: dict[str, DamageRoutine]) -> dict[str, tuple[AuditIssue, ...]]:
    return {routine_id: audit_routine(routine) for routine_id, routine in routines.items()}
