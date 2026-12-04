from __future__ import annotations

from dataclasses import replace

from dpr.benchmarks import (
    eldritch_knight_cme_true_strike_cold_start_20,
    valor_bard_dual_scimitar_cold_start_20,
    wizard_cme_scorching_ray_cold_start_20,
)
from dpr.core import DamageRoutine, calculate_routine


def wizard_cme_scorching_ray() -> DamageRoutine:
    """Compatibility wrapper for the audited two-round Wizard route."""

    return replace(
        wizard_cme_scorching_ray_cold_start_20(),
        name="20级法师：9环咒唤微元素群 + 8环灼热射线（冷启动）",
    )


def valor_bard_warlock_fighter_turret() -> DamageRoutine:
    """Compatibility wrapper for the legal Valor Attack-action sequence."""

    return replace(
        valor_bard_dual_scimitar_cold_start_20(),
        name="勇气学院16 / 魔契师2 / 战士2：CME炮台（冷启动）",
    )


def eldritch_knight_polearm() -> DamageRoutine:
    """Compatibility wrapper for the audited EK cold-start route."""

    return replace(
        eldritch_knight_cme_true_strike_cold_start_20(),
        name="20级奥法骑士：长柄武器 + CME4 + 动作如潮（冷启动）",
    )


def main() -> None:
    routines = (
        wizard_cme_scorching_ray(),
        valor_bard_warlock_fighter_turret(),
        eldritch_knight_polearm(),
    )
    for routine in routines:
        result = calculate_routine(routine)
        print(f"\n## {result.name}")
        print(f"- all_hit_damage: {result.all_hit_damage:.2f}")
        print(f"- expected_damage_total: {result.expected_damage:.2f}")
        print(f"- setup_amortized_dpr: {result.setup_amortized_dpr:.2f}")
        print(f"- steady_state_dpr: {result.steady_state_dpr:.2f}")
        print(f"- range_band: {result.range_band}")
        print(f"- burst_window: {result.burst_window}")
        print(f"- recovery: {result.recovery}")
        print(f"- setup: {result.setup}")
        print(f"- resources: {', '.join(result.resources)}")
        for round_result in result.rounds:
            print(f"  - round {round_result.round_number}: expected={round_result.expected_damage:.2f}")


if __name__ == "__main__":
    main()
