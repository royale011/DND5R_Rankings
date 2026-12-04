from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from .audit import audit_routine
from .model import AssumptionVariant, DamageRoutine, DprCategory
from .reference import RANK_ORDER
from .report import RankedRoutineResult, rank_routine


DOMINANCE_RATIO_FOR_EX = 1.5
MIN_THRESHOLD_RANK_FOR_EX = "S"


@dataclass(frozen=True)
class CalibrationRow:
    level: int
    category: DprCategory
    option: str
    routine: str
    variant: AssumptionVariant
    calibration_role: str
    assumptions: str
    calculation: str
    reference_cr: str
    reference_hp: float
    reference_ac: float
    reference_targets: int
    all_hit_damage: float
    expected_damage: float
    steady_state_dpr: float
    setup_amortized_dpr: float
    cold_start_dpr: float | None
    percent_hp: float
    threshold_rank: str
    dominance_ratio: float | None
    ex_candidate: bool
    ex_verified: bool
    default_calibrated_rank: str
    ceiling_rank: str
    notes: str


def rank_index(rank: str) -> int:
    return RANK_ORDER.index(rank)


def is_rank_at_least(rank: str, minimum: str) -> bool:
    return rank_index(rank) <= rank_index(minimum)


def _option_name(routine: DamageRoutine) -> str:
    return routine.option_name or routine.name


def _assumptions(routine: DamageRoutine) -> str:
    if routine.variant == "default":
        if routine.calibration_role == "peak_only":
            return "默认优化峰值：普通配置但已有战前/前置设置；仅展示有利上限，需配对冷启动/设置折算行才可改写默认评级。"
        return "默认优化：不计入特定稀有/珍稀/传奇魔法物品，不预设瘫痪等外部状态。"
    if routine.variant == "item_ceiling":
        return "物品上限：依赖特定魔法物品，仅用于上限比较，不改写默认评级。"
    return "状态上限：依赖目标已有关键状态或外部配合，仅用于上限说明。"


def _calculation(row: RankedRoutineResult) -> str:
    parts: list[str] = []
    for event in row.result.events:
        parts.append(f"{event.count}x {event.name}")
    for event in row.result.vex_events:
        parts.append(f"{event.count}x {event.name} (Vex chain)")
    for event in row.result.vex_sequence_events:
        round_counts = "/".join(str(round_result.count) for round_result in event.rounds)
        round_orders = "; ".join(
            f"R{round_result.round_number} no-Vex={'>'.join(round_result.sequence_without_vex)} "
            f"with-Vex={'>'.join(round_result.sequence_with_vex)}"
            for round_result in event.rounds
        )
        rider = (
            f"; first-hit rider {event.first_hit_rider_name}, expected triggers "
            f"{event.first_hit_rider_expected_triggers:.3f}, expected damage "
            f"{event.first_hit_rider_expected_damage:.2f}"
            if event.first_hit_rider_name is not None
            else ""
        )
        parts.append(
            f"{event.name} (stateful Vex sequence, attacks by round {round_counts}; "
            f"{round_orders}{rider})"
        )
    for event in row.result.save_events:
        parts.append(f"{event.count}x {event.name} vs {event.target_count} targets ({event.save_ability} save)")
    for event in row.result.direct_events:
        parts.append(f"{event.count}x {event.name}")
    for event in row.result.conditional_events:
        parts.append(f"{event.name} if trigger chance {event.trigger_chance:.3f}")
    for event in row.result.first_hit_rider_events:
        parts.append(f"{event.name} on first hit, trigger chance {event.trigger_chance:.3f}")
    for event in row.result.first_hit_advantage_events:
        parts.append(
            f"{event.name} ({event.count} attacks; first hit applies {event.first_hit_rider_name} "
            f"and persistent later-attack Advantage; trigger chance {event.condition_trigger_chance:.3f})"
        )
    for event in row.result.miss_advantage_sequence_events:
        round_states = "; ".join(
            f"R{round_result.round_number} state={round_result.start_advantage_chance:.3f}->"
            f"{round_result.end_advantage_chance:.3f}"
            for round_result in event.rounds
        )
        parts.append(
            f"{event.name} (miss-to-next-Advantage sequence; empowered attacks "
            f"{event.expected_empowered_attacks:.3f}; {round_states})"
        )
    for event in row.result.hit_pool_events:
        parts.append(f"{event.name}, {event.expected_spent_dice:.2f}/{event.dice_count} dice expected")
    for event in row.result.miss_reroll_events:
        parts.append(f"{event.name}, trigger chance {event.trigger_chance:.3f}")
    return "; ".join(parts)


def _format_notes(row: RankedRoutineResult) -> str:
    notes = list(row.result.notes)
    if row.routine.resources:
        notes.append(f"Resources: {', '.join(row.routine.resources)}")
    ledger = row.routine.execution
    if ledger:
        action_rows = []
        for round_plan in ledger.rounds:
            spends = list(round_plan.actions)
            spends.extend(f"BA {value}" for value in round_plan.bonus_actions)
            spends.extend(f"Reaction {value}" for value in round_plan.reactions)
            action_rows.append(f"{round_plan.phase} {round_plan.round_number}: {', '.join(spends) or 'no action spend'}")
        notes.append(
            "Execution: "
            f"prep={ledger.preparation_time}; duration={ledger.duration}; concentration={ledger.concentration}; "
            f"horizon={ledger.damage_rounds}; {' | '.join(action_rows)}"
        )
        if ledger.resource_uses:
            resource_rows = []
            for resource in ledger.resource_uses:
                available = "?" if resource.available is None else f"{resource.available:g}"
                resource_rows.append(
                    f"{resource.name} {resource.amount:g}/{available} {resource.recovery} {resource.phase} {resource.round_number}"
                )
            notes.append(f"Resource ledger: {'; '.join(resource_rows)}")
        notes.append(f"Target access: {ledger.target_access}")
        notes.append(f"Failure points: {', '.join(ledger.failure_points)}")
    return " ".join(notes)


def _ranked_rows(routines: dict[str, DamageRoutine]) -> list[RankedRoutineResult]:
    rows: list[RankedRoutineResult] = []
    for routine in routines.values():
        if routine.exclude_from_calibration:
            continue
        errors = [issue.message for issue in audit_routine(routine) if issue.severity == "error"]
        if errors:
            raise ValueError(f"Routine {routine.name!r} failed execution audit: {'; '.join(errors)}")
        rows.append(rank_routine(routine))
    return sorted(rows, key=lambda row: (row.level, row.category, row.routine.variant, -row.result.scored_dpr, row.result.name))


def _dominance_pools(rows: list[RankedRoutineResult]) -> dict[tuple[int, DprCategory, AssumptionVariant], list[RankedRoutineResult]]:
    pools: dict[tuple[int, DprCategory, AssumptionVariant], list[RankedRoutineResult]] = {}
    for row in rows:
        if row.routine.variant == "condition_ceiling" or row.routine.calibration_role == "peak_only":
            continue
        key = (row.level, row.category, row.routine.variant)
        pools.setdefault(key, []).append(row)

        if row.routine.variant == "default":
            pools.setdefault((row.level, row.category, "item_ceiling"), []).append(row)

    for pool in pools.values():
        pool.sort(key=lambda row: row.result.scored_dpr, reverse=True)
    return pools


def _dominance_ratio(row: RankedRoutineResult, pool: list[RankedRoutineResult] | None) -> float | None:
    if not pool or pool[0] is not row:
        return None
    if len(pool) < 2 or pool[1].result.scored_dpr <= 0:
        return None
    return row.result.scored_dpr / pool[1].result.scored_dpr


def _is_ex_candidate(row: RankedRoutineResult, dominance_ratio: float | None) -> bool:
    return (
        is_rank_at_least(row.rank_pressure, "EX")
        or (
            dominance_ratio is not None
            and dominance_ratio >= DOMINANCE_RATIO_FOR_EX
            and is_rank_at_least(row.rank_pressure, MIN_THRESHOLD_RANK_FOR_EX)
        )
    )


def _calibrated_rank(row: RankedRoutineResult) -> str:
    # EX remains a legacy mathematical-pressure sentinel inside the DPR model.
    # Ordered review ranks are capped at S+ even when the route passes the
    # separate realized-impact audit for a break-risk label.
    if row.rank_pressure == "EX":
        return "S+"
    return row.rank_pressure


def build_calibration_rows(routines: dict[str, DamageRoutine]) -> tuple[CalibrationRow, ...]:
    ranked = _ranked_rows(routines)
    pools = _dominance_pools(ranked)
    output: list[CalibrationRow] = []

    for row in ranked:
        routine = row.routine
        pool = None
        if routine.variant != "condition_ceiling":
            pool = pools.get((row.level, row.category, routine.variant))
        dominance = _dominance_ratio(row, pool)
        ex_candidate = _is_ex_candidate(row, dominance)
        calibrated = _calibrated_rank(row)

        default_rank = calibrated if routine.variant == "default" and routine.calibration_role == "primary" else "-"
        ceiling_rank = calibrated if routine.variant != "default" or routine.calibration_role == "peak_only" else "-"

        output.append(
            CalibrationRow(
                level=row.level,
                category=row.category,
                option=_option_name(routine),
                routine=row.result.name,
                variant=routine.variant,
                calibration_role=routine.calibration_role,
                assumptions=_assumptions(routine),
                calculation=_calculation(row),
                reference_cr=row.reference_cr,
                reference_hp=row.reference_hp,
                reference_ac=row.reference_ac,
                reference_targets=row.reference_targets,
                all_hit_damage=row.result.all_hit_damage,
                expected_damage=row.result.expected_damage,
                steady_state_dpr=row.result.steady_state_dpr,
                setup_amortized_dpr=row.result.setup_amortized_dpr,
                cold_start_dpr=row.result.cold_start_dpr,
                percent_hp=row.percent_hp,
                threshold_rank=row.rank_pressure,
                dominance_ratio=dominance,
                ex_candidate=ex_candidate,
                ex_verified=routine.ex_realized,
                default_calibrated_rank=default_rank,
                ceiling_rank=ceiling_rank,
                notes=_format_notes(row),
            )
        )

    return tuple(output)


def markdown_matrix(rows: tuple[CalibrationRow, ...]) -> str:
    lines = [
        "# DPR Calibration Matrix",
        "",
        "> Generated calibration data. `阈值评级` uses the routine's declared burst window after tempo accounting. `EX候选` is a legacy mathematical-pressure diagnostic; `EX验证` means the route also passed the realized-impact audit for possible break-risk labeling. Neither field creates an ordered `EX` rank.",
        "",
        "## Calibration Rules",
        "",
        f"- Legacy EX-pressure candidacy requires either the raw threshold or at least {MIN_THRESHOLD_RANK_FOR_EX} pressure plus {DOMINANCE_RATIO_FOR_EX:.1f}x horizontal dominance. Ordered output is always capped at S+; a legal, same-tier, action/resource-audited realized impact can support a separate `[破界：遭遇]` audit but cannot unlock an EX rank.",
        "- `幻影师护臂` is only an item-ceiling assumption. It can create legacy EX-pressure ceiling evidence, but does not change default ranks.",
        "- A default prebuffed row with prior setup is `peak_only`: it stays visible as a favorable ceiling, but only a paired round-indexed cold-start/setup-amortized row supplies default rank evidence.",
        "- Vex is included only as a strictly round-ordered sequence that exposes both state-dependent orders. Those orders may only rearrange the same Vex/non-Vex multiset; adjacent rounds carry the exact state, while an omitted intervening turn resets it before the next declared round.",
        "- Great Weapon Master is modeled as per qualifying Attack-action hit. It is not applied to Polearm Master or Illusionist's Bracers bonus-action hits.",
        "- Great Weapon Fighting is modeled with the broad benchmark reading: eligible attack damage dice of 1-2 count as 3. This is table-sensitive when applied to rider dice.",
        "",
        "| Level | Category | Option | Variant | Evidence | Routine | Ref CR | HP x Targets | AC | All-hit | Expected | Steady | Setup-amortized | Cold-start | % HP | 阈值评级 | Dominance | EX候选 | EX验证 | 默认校准评级 | 上限评级 | Assumptions |",
        "|---:|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---|---|---|---|---|",
    ]
    for row in rows:
        dominance = "-" if row.dominance_ratio is None else f"{row.dominance_ratio:.2f}x"
        cold_start = "-" if row.cold_start_dpr is None else f"{row.cold_start_dpr:.2f}"
        lines.append(
            "| "
            f"{row.level} | {row.category} | {row.option} | {row.variant} | {row.calibration_role} | {row.routine} | "
            f"{row.reference_cr} | {row.reference_hp:g} x {row.reference_targets} | {row.reference_ac:g} | "
            f"{row.all_hit_damage:.2f} | {row.expected_damage:.2f} | {row.steady_state_dpr:.2f} | "
            f"{row.setup_amortized_dpr:.2f} | {cold_start} | {row.percent_hp:.1f}% | "
            f"{row.threshold_rank} | {dominance} | {row.ex_candidate} | {row.ex_verified} | "
            f"{row.default_calibrated_rank} | {row.ceiling_rank} | {row.assumptions} |"
        )

    lines.extend(["", "## Calculation Details", ""])
    for row in rows:
        lines.extend(
            [
                f"### Lv{row.level} {row.routine}",
                "",
                f"- Option: {row.option}",
                f"- Variant: {row.variant}",
                f"- Evidence role: {row.calibration_role}",
                f"- Calculation: {row.calculation}",
                f"- Notes: {row.notes}" if row.notes else "- Notes: none",
                "",
            ]
        )
    return "\n".join(lines)


def write_matrix_reports(
    routines: dict[str, DamageRoutine],
    markdown_path: str = "loot/dpr-calibration-matrix.md",
    json_path: str = "loot/dpr-calibration-matrix.json",
) -> tuple[CalibrationRow, ...]:
    rows = build_calibration_rows(routines)
    md_path = Path(markdown_path)
    json_out = Path(json_path)
    md_path.parent.mkdir(parents=True, exist_ok=True)
    json_out.parent.mkdir(parents=True, exist_ok=True)
    md_path.write_text(markdown_matrix(rows), encoding="utf-8", newline="\n")
    json_out.write_text(
        json.dumps([asdict(row) for row in rows], ensure_ascii=False, indent=2),
        encoding="utf-8",
        newline="\n",
    )
    return rows
