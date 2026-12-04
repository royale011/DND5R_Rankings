from __future__ import annotations

from dataclasses import dataclass

from .audit import audit_routine
from .calculator import RoutineResult, calculate_routine
from .model import DamageRoutine, DprCategory
from .reference import rank_for_percent, reference_for


@dataclass(frozen=True)
class RankedRoutineResult:
    routine: DamageRoutine
    result: RoutineResult
    category: DprCategory
    level: int
    reference_cr: str
    reference_hp: float
    reference_ac: float
    reference_targets: int
    percent_hp: float
    rank_pressure: str
    steady_percent_hp: float
    setup_percent_hp: float
    cold_start_percent_hp: float | None
    steady_rank_pressure: str
    setup_rank_pressure: str
    cold_start_rank_pressure: str | None


def rank_routine(routine: DamageRoutine, level: int | None = None, category: DprCategory | None = None) -> RankedRoutineResult:
    errors = [issue.message for issue in audit_routine(routine) if issue.severity == "error"]
    if errors:
        raise ValueError(f"Routine {routine.name!r} failed execution audit: {'; '.join(errors)}")
    if level is not None and routine.level is not None and level != routine.level:
        raise ValueError("A routine's level cannot be overridden without rebuilding its target AC/save and execution assumptions.")
    if category is not None and routine.category is not None and category != routine.category:
        raise ValueError("A routine's category cannot be overridden without rebuilding its target and range assumptions.")
    actual_level = level if level is not None else routine.level
    actual_category = category if category is not None else routine.category
    if actual_level is None:
        raise ValueError(f"Routine {routine.name!r} has no level.")
    if actual_category is None:
        raise ValueError(f"Routine {routine.name!r} has no DPR category.")

    result = calculate_routine(routine)
    _, cr_stats, target_count = reference_for(actual_level, actual_category)
    denominator = cr_stats.median_hp * target_count
    steady_percent_hp = result.steady_state_dpr / denominator * 100 if denominator else 0
    setup_percent_hp = result.setup_amortized_dpr / denominator * 100 if denominator else 0
    cold_start_percent_hp = (
        result.cold_start_dpr / denominator * 100 if denominator and result.cold_start_dpr is not None else None
    )
    percent_hp = result.scored_dpr / denominator * 100 if denominator else 0
    return RankedRoutineResult(
        routine=routine,
        result=result,
        category=actual_category,
        level=actual_level,
        reference_cr=cr_stats.cr,
        reference_hp=cr_stats.median_hp,
        reference_ac=cr_stats.median_ac,
        reference_targets=target_count,
        percent_hp=percent_hp,
        rank_pressure=rank_for_percent(actual_category, percent_hp),
        steady_percent_hp=steady_percent_hp,
        setup_percent_hp=setup_percent_hp,
        cold_start_percent_hp=cold_start_percent_hp,
        steady_rank_pressure=rank_for_percent(actual_category, steady_percent_hp),
        setup_rank_pressure=rank_for_percent(actual_category, setup_percent_hp),
        cold_start_rank_pressure=(
            rank_for_percent(actual_category, cold_start_percent_hp) if cold_start_percent_hp is not None else None
        ),
    )


def markdown_report(rows: tuple[RankedRoutineResult, ...]) -> str:
    lines = [
        "# DPR Calculated Benchmarks",
        "",
        "> Generated report. Treat `rank_pressure` as math pressure, not final review rank.",
        "",
        "| Level | Category | Routine | Ref CR | Ref HP x Targets | AC | All-hit | Total expected | Steady DPR | Setup-amortized | Cold-start | Scored % HP | Rank pressure | Setup | Recovery |",
        "|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|",
    ]
    for row in rows:
        result = row.result
        cold_start = "-" if result.cold_start_dpr is None else f"{result.cold_start_dpr:.2f}"
        lines.append(
            "| "
            f"{row.level} | {row.category} | {result.name} | {row.reference_cr} | "
            f"{row.reference_hp:g} x {row.reference_targets} | {row.reference_ac:g} | "
            f"{result.all_hit_damage:.2f} | {result.expected_damage:.2f} | {result.steady_state_dpr:.2f} | "
            f"{result.setup_amortized_dpr:.2f} | {cold_start} | "
            f"{row.percent_hp:.1f}% | {row.rank_pressure} | {result.burst_window}: {result.setup} | {result.recovery} |"
        )
    lines.extend(["", "## Event Details", ""])
    for row in rows:
        lines.append(f"### Lv{row.level} {row.result.name}")
        lines.append("")
        for event in row.result.events:
            lines.append(
                f"- {event.name}: count={event.count}, hit={event.hit_chance:.3f}, miss={event.miss_chance:.3f}, "
                f"crit={event.crit_chance:.3f}, crit_min={event.crit_min}, crit_on_hit={event.crit_on_hit}, "
                f"miss_damage={event.miss_damage:.2f}, "
                f"all-hit={event.all_hit_damage:.2f}, "
                f"expected={event.expected_damage:.2f}"
            )
        for event in row.result.vex_events:
            lines.append(
                f"- {event.name}: Vex chain count={event.count}, "
                f"normal hit/crit={event.normal_hit_chance:.3f}/{event.normal_crit_chance:.3f}, "
                f"adv hit/crit={event.advantage_hit_chance:.3f}/{event.advantage_crit_chance:.3f}, "
                f"crit_min={event.crit_min}, crit_on_hit={event.crit_on_hit}, "
                f"all-hit={event.all_hit_damage:.2f}, expected={event.expected_damage:.2f}"
            )
        for event in row.result.vex_sequence_events:
            rider_summary = ""
            if event.first_hit_rider_name is not None:
                rider_summary = (
                    f", first-hit rider={event.first_hit_rider_name} "
                    f"triggers/critical-triggers={event.first_hit_rider_expected_triggers:.3f}/"
                    f"{event.first_hit_rider_expected_critical_triggers:.3f}, "
                    f"rider expected={event.first_hit_rider_expected_damage:.2f}"
                )
            lines.append(
                f"- {event.name}: stateful Vex sequence count={event.count}, "
                f"normal hit/crit={event.normal_hit_chance:.3f}/{event.normal_crit_chance:.3f}, "
                f"adv hit/crit={event.advantage_hit_chance:.3f}/{event.advantage_crit_chance:.3f}, "
                f"all-hit={event.all_hit_damage:.2f}, expected={event.expected_damage:.2f}"
                f"{rider_summary}"
            )
            for round_result in event.rounds:
                no_vex_order = ">".join(round_result.sequence_without_vex)
                with_vex_order = ">".join(round_result.sequence_with_vex)
                round_rider_summary = ""
                if event.first_hit_rider_name is not None:
                    round_rider_summary = (
                        f"rider triggers/critical-triggers="
                        f"{round_result.first_hit_rider_expected_triggers:.3f}/"
                        f"{round_result.first_hit_rider_expected_critical_triggers:.3f}, "
                        f"rider expected={round_result.first_hit_rider_expected_damage:.2f}, "
                    )
                lines.append(
                    f"- {event.name} R{round_result.round_number}: count={round_result.count}, "
                    f"orders no-Vex={no_vex_order}, with-Vex={with_vex_order}, "
                    f"Vex start/end={round_result.start_vex_chance:.3f}/{round_result.end_vex_chance:.3f}, "
                    f"{round_rider_summary}"
                    f"all-hit={round_result.all_hit_damage:.2f}, expected={round_result.expected_damage:.2f}"
                )
        for event in row.result.save_events:
            lines.append(
                f"- {event.name}: count={event.count}, targets={event.target_count}, "
                f"save={event.save_ability}, fail={event.fail_chance:.3f}, all-failed={event.all_failed_damage:.2f}, "
                f"expected={event.expected_damage:.2f}"
            )
        for event in row.result.direct_events:
            lines.append(
                f"- {event.name}: count={event.count}, targets={event.target_count}, "
                f"damage={event.damage:.2f}"
            )
        for event in row.result.conditional_events:
            lines.append(
                f"- {event.name}: trigger={event.trigger_chance:.3f}, targets={event.target_count}, "
                f"all-triggered={event.all_triggered_damage:.2f}, expected={event.expected_damage:.2f}"
            )
        for event in row.result.first_hit_rider_events:
            lines.append(
                f"- {event.name}: first-hit trigger={event.trigger_chance:.3f}, "
                f"first-hit crit={event.first_hit_crit_chance:.3f}, targets={event.target_count}, "
                f"all-triggered={event.all_triggered_damage:.2f}, expected={event.expected_damage:.2f}"
            )
        for event in row.result.first_hit_advantage_events:
            lines.append(
                f"- {event.name}: first-hit persistent-Advantage sequence count={event.count}, "
                f"normal hit/crit={event.normal_hit_chance:.3f}/{event.normal_crit_chance:.3f}, "
                f"advantage hit/crit={event.advantage_hit_chance:.3f}/{event.advantage_crit_chance:.3f}, "
                f"condition trigger={event.condition_trigger_chance:.3f}, "
                f"first-hit critical trigger={event.first_hit_critical_trigger_chance:.3f}, "
                f"rider={event.first_hit_rider_name}, rider expected={event.first_hit_rider_expected_damage:.2f}, "
                f"all-hit={event.all_hit_damage:.2f}, expected={event.expected_damage:.2f}"
            )
        for event in row.result.miss_advantage_sequence_events:
            lines.append(
                f"- {event.name}: miss-to-next-Advantage sequence count={event.count}, "
                f"empowered attacks={event.expected_empowered_attacks:.3f}, "
                f"reroll increment={event.reroll_increment:.2f}, "
                f"all-hit={event.all_hit_damage:.2f}, expected={event.expected_damage:.2f}"
            )
            for round_result in event.rounds:
                lines.append(
                    f"- {event.name} R{round_result.round_number}: count={round_result.count}, "
                    f"state start/end={round_result.start_advantage_chance:.3f}/"
                    f"{round_result.end_advantage_chance:.3f}, "
                    f"empowered attacks={round_result.expected_empowered_attacks:.3f}, "
                    f"all-hit={round_result.all_hit_damage:.2f}, "
                    f"expected={round_result.expected_damage:.2f}"
                )
        for event in row.result.hit_pool_events:
            lines.append(
                f"- {event.name}: dice={event.dice_count}, spent={event.expected_spent_dice:.2f} expected/"
                f"{event.all_spent_dice} all-hit, all-hit={event.all_hit_damage:.2f}, "
                f"expected={event.expected_damage:.2f}"
            )
        for event in row.result.miss_reroll_events:
            lines.append(
                f"- {event.name}: uses={event.uses}, trigger={event.trigger_chance:.3f}, "
                f"all-hit={event.all_hit_damage:.2f}, expected={event.expected_damage:.2f}"
            )
        if row.result.resources:
            lines.append(f"- Resources: {', '.join(row.result.resources)}")
        if row.routine.execution:
            ledger = row.routine.execution
            lines.append(
                f"- Tempo ranks: steady={row.steady_rank_pressure}, setup-amortized={row.setup_rank_pressure}, "
                f"cold-start={row.cold_start_rank_pressure or '-'}; horizon/setup/precombat rounds="
                f"{ledger.damage_rounds}/{ledger.combat_setup_rounds}/{ledger.precombat_setup_rounds}"
            )
            for round_result in row.result.rounds:
                lines.append(
                    f"- Round {round_result.round_number}: all-hit={round_result.all_hit_damage:.2f}, "
                    f"expected={round_result.expected_damage:.2f}"
                )
            lines.append(
                f"- Execution: preparation={ledger.preparation_time}; duration={ledger.duration}; "
                f"concentration={ledger.concentration}; target access={ledger.target_access or 'unstated'}"
            )
            for resource in ledger.resource_uses:
                available = "?" if resource.available is None else f"{resource.available:g}"
                lines.append(
                    f"- Resource ledger: {resource.name} {resource.amount:g}/{available}, "
                    f"recovery={resource.recovery}, timing={resource.timing}"
                )
        for issue in audit_routine(row.routine):
            lines.append(f"- Audit {issue.severity}: {issue.message}")
        for note in row.result.notes:
            lines.append(f"- Note: {note}")
        lines.append("")
    return "\n".join(lines)
