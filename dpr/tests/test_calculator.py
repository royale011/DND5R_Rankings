from __future__ import annotations

from dataclasses import asdict
import json
import unittest

from dpr.core import (
    ActionRound,
    AttackEvent,
    ConditionalDamageEvent,
    DamageDice,
    DamageRoutine,
    ExecutionLedger,
    HitPoolDamageEvent,
    MissRerollEvent,
    SaveEvent,
    VexChainEvent,
    VexAttackProfile,
    VexFirstHitRider,
    VexSequenceEvent,
    VexSequenceRound,
    calculate_routine,
    rank_routine,
)
from dpr.core.calculator import hit_and_crit_chance, save_fail_chance
from dpr.core.matrix import build_calibration_rows
from dpr.core.report import markdown_report


class CalculatorTests(unittest.TestCase):
    @staticmethod
    def _one_round_execution() -> ExecutionLedger:
        return ExecutionLedger(
            rounds=(ActionRound("combat", 1, actions=("Attack",), action_types=("attack",)),),
            target_access="target is in reach",
            failure_points=("attack misses",),
        )

    def test_hit_and_crit_normal(self) -> None:
        event = AttackEvent("test", 1, attack_bonus=5, target_ac=15)
        hit, crit = hit_and_crit_chance(event)
        self.assertAlmostEqual(hit, 0.55)
        self.assertAlmostEqual(crit, 0.05)

    def test_fractional_median_ac_interpolates_adjacent_real_ac_values(self) -> None:
        event = AttackEvent("median AC", 1, attack_bonus=5, target_ac=15.5)
        hit, crit = hit_and_crit_chance(event)
        self.assertAlmostEqual(hit, (0.55 + 0.50) / 2)
        self.assertAlmostEqual(crit, 0.05)

    def test_expanded_crit_range(self) -> None:
        event_19 = AttackEvent("champion", 1, attack_bonus=5, target_ac=15, crit_min=19)
        event_18 = AttackEvent("superior champion", 1, attack_bonus=5, target_ac=15, crit_min=18)
        self.assertAlmostEqual(hit_and_crit_chance(event_19)[1], 0.10)
        self.assertAlmostEqual(hit_and_crit_chance(event_18)[1], 0.15)

    def test_expanded_crit_range_with_advantage(self) -> None:
        event = AttackEvent("adv champion", 1, attack_bonus=5, target_ac=15, crit_min=18, advantage="advantage")
        _, crit = hit_and_crit_chance(event)
        self.assertAlmostEqual(crit, 1 - (17 / 20) ** 2)

    def test_crit_on_hit_with_advantage(self) -> None:
        event = AttackEvent("paralyzed", 1, attack_bonus=5, target_ac=15, advantage="advantage", crit_on_hit=True)
        hit, crit = hit_and_crit_chance(event)
        self.assertAlmostEqual(hit, 0.7975)
        self.assertAlmostEqual(crit, hit)

    def test_crit_doubles_dice_not_flat(self) -> None:
        routine = DamageRoutine(
            name="crit test",
            level=1,
            category="close_burst",
            events=(AttackEvent("hit", 1, 5, (DamageDice(1, 8),), flat_damage=4, target_ac=15),),
            burst_window="cold_start",
            recovery="at_will",
            range_band="5",
            setup="none",
            execution=self._one_round_execution(),
        )
        result = calculate_routine(routine)
        self.assertAlmostEqual(result.all_hit_damage, 8.5)
        self.assertAlmostEqual(result.expected_damage, 0.55 * 8.5 + 0.05 * 4.5)

    def test_gwf_dice_floor(self) -> None:
        self.assertAlmostEqual(DamageDice(1, 6, minimum_roll=3).average, 4.0)
        self.assertAlmostEqual(DamageDice(2, 6, minimum_roll=3).average, 8.0)
        self.assertAlmostEqual(DamageDice(1, 4, minimum_roll=3).average, 3.25)

    def test_vex_sequence_carries_state_and_uses_the_declared_adaptive_order(self) -> None:
        routine = DamageRoutine(
            name="stateful Vex test",
            level=1,
            category="close_sustained",
            vex_sequence_events=(
                VexSequenceEvent(
                    name="Vex and non-Vex attacks",
                    attack_bonus=5,
                    target_ac=15,
                    damage=(DamageDice(1, 6),),
                    rounds=(
                        VexSequenceRound(1, ("vex",)),
                        VexSequenceRound(
                            2,
                            sequence_without_vex=("other", "vex"),
                            sequence_with_vex=("vex", "other"),
                        ),
                    ),
                ),
            ),
            burst_window="sustained",
            recovery="at_will",
            range_band="5 feet",
            setup="none",
            execution=ExecutionLedger(
                rounds=(
                    ActionRound("combat", 1, actions=("Attack",), action_types=("attack",)),
                    ActionRound("combat", 2, actions=("Attack",), action_types=("attack",)),
                ),
                damage_rounds=2,
                target_access="target remains in reach",
                failure_points=("attacks miss",),
            ),
        )

        result = calculate_routine(routine)
        sequence = result.vex_sequence_events[0]
        self.assertEqual(sequence.count, 3)
        self.assertAlmostEqual(sequence.rounds[0].start_vex_chance, 0.0)
        self.assertAlmostEqual(sequence.rounds[0].end_vex_chance, 0.55)
        self.assertAlmostEqual(sequence.rounds[1].start_vex_chance, 0.55)
        self.assertAlmostEqual(sequence.rounds[1].end_vex_chance, 0.2475)
        self.assertAlmostEqual(sequence.expected_damage, 7.3207553125)
        self.assertAlmostEqual(sequence.all_hit_damage, 10.5)
        self.assertEqual(sequence.rounds[1].sequence_without_vex, ("other", "vex"))
        self.assertEqual(sequence.rounds[1].sequence_with_vex, ("vex", "other"))

    def test_vex_sequence_supports_heterogeneous_attacks_and_first_hit_rider(self) -> None:
        routine = DamageRoutine(
            name="Rogue heterogeneous Vex test",
            level=1,
            category="close_sustained",
            vex_sequence_events=(
                VexSequenceEvent(
                    name="shortsword, Nick scimitar, and Dual Wielder rapier",
                    attack_bonus=6,
                    target_ac=15,
                    attack_profiles=(
                        VexAttackProfile(
                            "shortsword",
                            "vex",
                            (DamageDice(1, 6),),
                            flat_damage=4,
                        ),
                        VexAttackProfile("Nick scimitar", "other", (DamageDice(1, 6),)),
                        VexAttackProfile("Dual Wielder rapier", "other", (DamageDice(1, 8),)),
                    ),
                    first_hit_rider=VexFirstHitRider(
                        "Sneak Attack",
                        (DamageDice(2, 6),),
                    ),
                    rounds=(
                        VexSequenceRound(
                            1,
                            ("shortsword", "Nick scimitar", "Dual Wielder rapier"),
                        ),
                    ),
                ),
            ),
            burst_window="sustained",
            recovery="at_will",
            range_band="5 feet",
            setup="adjacent ally supplies Sneak Attack",
            execution=self._one_round_execution(),
        )

        sequence = calculate_routine(routine).vex_sequence_events[0]

        self.assertAlmostEqual(sequence.expected_damage, 17.57675)
        self.assertAlmostEqual(sequence.all_hit_damage, 22.5)
        self.assertAlmostEqual(sequence.first_hit_rider_expected_triggers, 0.936)
        self.assertAlmostEqual(
            sequence.first_hit_rider_expected_critical_triggers,
            0.078,
        )
        self.assertAlmostEqual(sequence.first_hit_rider_expected_damage, 7.098)
        self.assertAlmostEqual(sequence.rounds[0].end_vex_chance, 0.0)

    def test_vex_sequence_rejects_non_increasing_rounds_and_attack_type_changes(self) -> None:
        descending = DamageRoutine(
            name="descending Vex rounds",
            vex_sequence_events=(
                VexSequenceEvent(
                    name="descending sequence",
                    attack_bonus=5,
                    rounds=(
                        VexSequenceRound(2, ("vex",)),
                        VexSequenceRound(1, ("vex",)),
                    ),
                ),
            ),
            burst_window="sustained",
            recovery="at_will",
            range_band="5 feet",
            setup="none",
        )
        changed_multiset = DamageRoutine(
            name="changed Vex multiset",
            vex_sequence_events=(
                VexSequenceEvent(
                    name="changed attack types",
                    attack_bonus=5,
                    rounds=(
                        VexSequenceRound(
                            1,
                            sequence_without_vex=("vex", "vex"),
                            sequence_with_vex=("vex", "other"),
                        ),
                    ),
                ),
            ),
            burst_window="sustained",
            recovery="at_will",
            range_band="5 feet",
            setup="none",
        )

        with self.assertRaisesRegex(ValueError, "strictly increasing"):
            calculate_routine(descending)
        with self.assertRaisesRegex(ValueError, "multiset"):
            calculate_routine(changed_multiset)

    def test_vex_sequence_gap_expires_carried_state(self) -> None:
        routine = DamageRoutine(
            name="gapped Vex sequence",
            vex_sequence_events=(
                VexSequenceEvent(
                    name="round 1 then round 3",
                    attack_bonus=5,
                    target_ac=15,
                    damage=(DamageDice(1, 6),),
                    rounds=(
                        VexSequenceRound(1, ("vex",)),
                        VexSequenceRound(3, ("other",)),
                    ),
                ),
            ),
            burst_window="sustained",
            recovery="at_will",
            range_band="5 feet",
            setup="none",
        )

        result = calculate_routine(routine)
        sequence = result.vex_sequence_events[0]
        self.assertAlmostEqual(sequence.rounds[0].end_vex_chance, 0.55)
        self.assertAlmostEqual(sequence.rounds[1].start_vex_chance, 0.0)
        self.assertAlmostEqual(sequence.rounds[1].expected_damage, 2.1)
        self.assertAlmostEqual(sequence.expected_damage, 4.2)

    def test_vex_sequence_orders_are_visible_in_report_matrix_and_json(self) -> None:
        from dpr.benchmarks import all_routines

        routine = all_routines()[
            "paladin-5-vex-shortsword-nick-scimitar-dual-wielder-at-will-three-round-sustained"
        ]
        expected_orders = "R2 no-Vex=vex>other>vex>vex with-Vex=vex>vex>other>vex"

        report = markdown_report((rank_routine(routine),))
        row = build_calibration_rows({"paladin-vex": routine})[0]
        serialized = json.dumps(asdict(row))

        self.assertIn(
            "orders no-Vex=vex>other>vex>vex, with-Vex=vex>vex>other>vex",
            report,
        )
        self.assertIn(expected_orders, row.calculation)
        self.assertIn(expected_orders, serialized)

    def test_crit_flat_damage_only_on_critical(self) -> None:
        routine = DamageRoutine(
            name="vorpal test",
            level=1,
            category="close_burst",
            events=(AttackEvent("vorpal", 1, 5, (DamageDice(1, 8),), target_ac=15, crit_flat_damage=30),),
            burst_window="cold_start",
            recovery="at_will",
            range_band="5",
            setup="none",
            execution=self._one_round_execution(),
        )
        result = calculate_routine(routine)
        self.assertAlmostEqual(result.all_hit_damage, 4.5)
        self.assertAlmostEqual(result.expected_damage, 0.55 * 4.5 + 0.05 * (4.5 + 30))

    def test_graze_miss_damage_does_not_count_as_hit_damage(self) -> None:
        routine = DamageRoutine(
            name="graze test",
            level=1,
            category="close_burst",
            events=(AttackEvent("greatsword", 1, 0, (DamageDice(2, 6),), flat_damage=5, target_ac=30, miss_damage=5),),
            burst_window="cold_start",
            recovery="at_will",
            range_band="5",
            setup="none",
        )
        result = calculate_routine(routine)
        event = result.events[0]
        self.assertAlmostEqual(event.hit_chance, 0.05)
        self.assertAlmostEqual(event.miss_chance, 0.95)
        self.assertAlmostEqual(result.expected_damage, 0.05 * 12 + 0.05 * 7 + 0.95 * 5)

    def test_conditional_damage_requires_at_least_one_hit(self) -> None:
        trigger = "attack"
        routine = DamageRoutine(
            name="searing smite test",
            level=1,
            category="close_burst",
            events=(AttackEvent(trigger, 2, 5, (DamageDice(1, 8),), target_ac=15),),
            conditional_events=(
                ConditionalDamageEvent(
                    "searing smite",
                    trigger_event_names=(trigger,),
                    damage=(DamageDice(2, 6, crit_doubles=False),),
                ),
            ),
            burst_window="cold_start",
            recovery="long_rest",
            range_band="5",
            setup="none",
        )
        result = calculate_routine(routine)
        self.assertAlmostEqual(result.conditional_events[0].trigger_chance, 1 - 0.45**2)
        self.assertAlmostEqual(result.conditional_events[0].expected_damage, (1 - 0.45**2) * 7)

    def test_hit_pool_damage_spends_only_on_successful_hits(self) -> None:
        trigger = "attack"
        routine = DamageRoutine(
            name="hit pool test",
            level=1,
            category="close_burst",
            events=(AttackEvent(trigger, 2, 5, (DamageDice(1, 8),), target_ac=15),),
            hit_pool_events=(HitPoolDamageEvent("maneuvers", (trigger,), dice_count=1, die_sides=12),),
            burst_window="cold_start",
            recovery="short_rest",
            range_band="5",
            setup="none",
        )
        result = calculate_routine(routine)
        self.assertAlmostEqual(result.hit_pool_events[0].all_hit_damage, 6.5)
        self.assertAlmostEqual(result.hit_pool_events[0].expected_spent_dice, 1 - 0.45**2)
        first_spent_die_crit_chance = 0.05 + 0.45 * 0.05
        self.assertAlmostEqual(result.hit_pool_events[0].expected_damage, ((1 - 0.45**2) + first_spent_die_crit_chance) * 6.5)

    def test_miss_reroll_event_adds_only_incremental_expected_damage(self) -> None:
        trigger = "attack"
        routine = DamageRoutine(
            name="miss reroll test",
            level=1,
            category="close_burst",
            events=(AttackEvent(trigger, 1, 5, (DamageDice(1, 8),), target_ac=15),),
            miss_reroll_events=(MissRerollEvent("reroll", (trigger,)),),
            burst_window="cold_start",
            recovery="at_will",
            range_band="5",
            setup="none",
        )
        result = calculate_routine(routine)
        first_roll = 0.55 * 4.5 + 0.05 * 4.5
        self.assertAlmostEqual(result.miss_reroll_events[0].trigger_chance, 0.45)
        self.assertAlmostEqual(result.expected_damage, first_roll + 0.45 * first_roll)
        self.assertAlmostEqual(result.all_hit_damage, 4.5)

    def test_miss_reroll_event_does_not_double_count_graze_damage(self) -> None:
        trigger = "attack"
        routine = DamageRoutine(
            name="graze reroll test",
            level=1,
            category="close_burst",
            events=(AttackEvent(trigger, 1, 5, (DamageDice(1, 8),), target_ac=15, miss_damage=5),),
            miss_reroll_events=(MissRerollEvent("reroll", (trigger,)),),
            burst_window="cold_start",
            recovery="at_will",
            range_band="5",
            setup="none",
        )
        result = calculate_routine(routine)
        first_roll = 0.55 * 4.5 + 0.05 * 4.5 + 0.45 * 5
        reroll_increment = 0.55 * 4.5 + 0.05 * 4.5 + 0.45 * 5 - 5
        self.assertAlmostEqual(result.expected_damage, first_roll + 0.45 * reroll_increment)

    def test_one_d20_reroll_keeps_other_advantage_die(self) -> None:
        trigger = "advantage attack"
        routine = DamageRoutine(
            name="one d20 reroll test",
            level=1,
            category="close_burst",
            events=(
                AttackEvent(
                    trigger,
                    1,
                    5,
                    (DamageDice(1, 8),),
                    target_ac=15,
                    advantage="advantage",
                ),
            ),
            miss_reroll_events=(
                MissRerollEvent("reroll one die", (trigger,), reroll_mode="one_d20"),
            ),
            burst_window="cold_start",
            recovery="at_will",
            range_band="5",
            setup="none",
        )
        result = calculate_routine(routine)
        normal_reroll_damage = 0.55 * 4.5 + 0.05 * 4.5
        self.assertAlmostEqual(
            result.miss_reroll_events[0].expected_damage,
            0.45**2 * normal_reroll_damage,
        )

    def test_paladin_searing_smite5_own_turn_uses_one_immediate_5d6_packet(self) -> None:
        from dpr.benchmarks import all_routines

        routine = all_routines()["paladin-20-greatsword-gwf-gwm-spirit-shroud-searing-smite5-graze"]
        result = calculate_routine(routine)
        self.assertEqual(result.first_hit_rider_events[0].all_triggered_damage, 20.0)
        self.assertEqual(len(result.conditional_events), 0)
        self.assertIn("5th-level slot: Spirit Shroud", routine.resources)
        self.assertIn("5th-level slot: Searing Smite", routine.resources)

    def test_noble_genies_cme_routes_use_exact_vex_nick_math_without_changing_ledgers(self) -> None:
        from dpr.benchmarks import all_routines

        routines = all_routines()
        prebuffed = routines["noble-genies-paladin-20-dual-wield-cme5-divine-favor"]
        cold_start = routines[
            "noble-genies-paladin-20-cme5-divine-favor-cold-start-(3-rounds)"
        ]
        prebuffed_result = calculate_routine(prebuffed)
        cold_start_result = calculate_routine(cold_start)

        self.assertAlmostEqual(prebuffed_result.expected_damage, 72.23875)
        self.assertAlmostEqual(cold_start_result.expected_damage, 129.0396875)
        self.assertAlmostEqual(cold_start_result.setup_amortized_dpr, 43.01322916666667)
        self.assertAlmostEqual(cold_start_result.steady_state_dpr, 77.7446875)
        self.assertEqual(rank_routine(prebuffed).rank_pressure, "A")
        self.assertEqual(rank_routine(cold_start).rank_pressure, "B+")
        self.assertEqual(prebuffed.calibration_role, "peak_only")

        prebuffed_sequence = prebuffed_result.vex_sequence_events[0]
        cold_sequence = cold_start_result.vex_sequence_events[0]
        self.assertEqual([round_result.count for round_result in prebuffed_sequence.rounds], [4])
        self.assertAlmostEqual(prebuffed_sequence.rounds[0].start_vex_chance, 0.0)
        self.assertAlmostEqual(prebuffed_sequence.rounds[0].end_vex_chance, 0.5)
        self.assertEqual([round_result.count for round_result in cold_sequence.rounds], [3, 4])
        self.assertAlmostEqual(cold_sequence.rounds[0].end_vex_chance, 0.5)
        self.assertAlmostEqual(cold_sequence.rounds[1].start_vex_chance, 0.5)

        self.assertEqual(len(prebuffed.execution.rounds), 3)
        self.assertEqual(prebuffed.execution.rounds[-1].bonus_actions, ("Dual Wielder attack",))
        self.assertEqual(
            [(resource.phase, resource.round_number) for resource in prebuffed.execution.resource_uses],
            [("precombat", -2), ("precombat", -1)],
        )
        self.assertEqual(cold_start.execution.combat_setup_rounds, 2)
        self.assertEqual(cold_start.execution.rounds[1].bonus_actions, ("Cast Divine Favor",))
        self.assertEqual(cold_start.execution.rounds[2].bonus_actions, ("Dual Wielder attack",))
        self.assertEqual(
            [resource.round_number for resource in cold_start.execution.resource_uses],
            [1, 2],
        )

    def test_save_half_damage(self) -> None:
        self.assertAlmostEqual(save_fail_chance(15, 4), 0.5)
        self.assertAlmostEqual(save_fail_chance(15, 2.5), (0.60 + 0.55) / 2)
        routine = DamageRoutine(
            name="save test",
            level=5,
            category="ranged_aoe",
            save_events=(
                SaveEvent(
                    "fire",
                    1,
                    15,
                    4,
                    (DamageDice(8, 6, crit_doubles=False),),
                    on_success="half",
                    target_count=3,
                ),
            ),
            burst_window="cold_start",
            recovery="long_rest",
            range_band="150",
            setup="cast",
        )
        result = calculate_routine(routine)
        self.assertAlmostEqual(result.all_hit_damage, 84)
        self.assertAlmostEqual(result.expected_damage, 63)

    def test_two_attack_vex_chain(self) -> None:
        routine = DamageRoutine(
            name="vex test",
            level=1,
            category="close_burst",
            vex_events=(VexChainEvent("rapier", 2, 5, (DamageDice(1, 8),), target_ac=15),),
            burst_window="cold_start",
            recovery="at_will",
            range_band="5",
            setup="none",
        )
        result = calculate_routine(routine)
        self.assertAlmostEqual(result.expected_damage, 6.130125)

    def test_four_attack_vex_chain_bounds(self) -> None:
        routine = DamageRoutine(
            name="vex test",
            level=1,
            category="close_burst",
            vex_events=(VexChainEvent("rapier", 4, 5, (DamageDice(1, 8),), target_ac=15),),
            burst_window="cold_start",
            recovery="at_will",
            range_band="5",
            setup="none",
        )
        result = calculate_routine(routine)
        normal_only = 4 * (0.55 * 4.5 + 0.05 * 4.5)
        advantage_only = 4 * (0.7975 * 4.5 + 0.0975 * 4.5)
        self.assertGreater(result.expected_damage, normal_only)
        self.assertLess(result.expected_damage, advantage_only)

    def test_rank_routine(self) -> None:
        routine = DamageRoutine(
            name="rank test",
            level=1,
            category="close_burst",
            events=(AttackEvent("hit", 1, 99, (DamageDice(2, 6),), target_ac=13),),
            burst_window="cold_start",
            recovery="at_will",
            range_band="5",
            setup="none",
            execution=self._one_round_execution(),
        )
        result = rank_routine(routine)
        self.assertEqual(result.reference_cr, "1")
        self.assertGreater(result.percent_hp, 20)

    def test_rank_routine_rejects_level_only_override(self) -> None:
        routine = DamageRoutine(
            name="fixed level assumptions",
            level=5,
            category="close_burst",
            events=(AttackEvent("hit", 1, 7, (DamageDice(1, 8),), target_ac=16),),
            burst_window="cold_start",
            recovery="at_will",
            range_band="5",
            setup="none",
            execution=self._one_round_execution(),
        )
        with self.assertRaisesRegex(ValueError, "cannot be overridden"):
            rank_routine(routine, level=20)

    def test_cme_bound_routines_are_close_burst(self) -> None:
        from dpr.benchmarks import all_routines

        routines = all_routines()
        self.assertEqual(routines["wizard-20-cme9-plus-scorching-ray8"].category, "close_burst")
        self.assertEqual(
            routines["valor-bard16-warlock2-fighter2-cme-turret-longbow-battle-magic"].category,
            "close_burst",
        )

    def test_valor_bard_bracers_dual_scimitar_extreme_case(self) -> None:
        from dpr.benchmarks import all_routines

        routine = all_routines()["valor-bard16-warlock2-fighter2-cme-turret-bracers-dual-scimitar"]
        result = calculate_routine(routine)
        self.assertEqual(routine.category, "close_burst")
        self.assertEqual(routine.variant, "item_ceiling")
        self.assertAlmostEqual(result.all_hit_damage, 643.0)
        self.assertAlmostEqual(result.expected_damage, 319.0)

    def test_valor_bard_vorpal_dual_scimitar_cases(self) -> None:
        from dpr.benchmarks import all_routines

        routines = all_routines()
        three_weapon = routines["valor-bard16-warlock2-fighter2-cme-turret-vorpal-dual-scimitar"]
        bracers = routines["valor-bard16-warlock2-fighter2-cme-turret-bracers-vorpal-dual-scimitar"]

        self.assertEqual(len([event for event in three_weapon.events if "scimitar" in event.name.lower()]), 3)
        self.assertEqual(len([event for event in bracers.events if "scimitar" in event.name.lower()]), 2)
        self.assertIn("Vorpal Scimitar", three_weapon.resources)
        self.assertNotIn("Vorpal Scimitar x2", three_weapon.resources)
        self.assertIn("Vorpal Scimitar", bracers.resources)
        self.assertNotIn("Vorpal Scimitar x2", bracers.resources)

        three_weapon_result = calculate_routine(three_weapon)
        bracers_result = calculate_routine(bracers)
        self.assertAlmostEqual(three_weapon_result.all_hit_damage, 534.5)
        self.assertAlmostEqual(three_weapon_result.expected_damage, 279.75)
        self.assertAlmostEqual(bracers_result.all_hit_damage, 646.0)
        self.assertAlmostEqual(bracers_result.expected_damage, 327.625)

    def test_valor_bard_bracers_dual_scimitar_paralyzed_case(self) -> None:
        from dpr.benchmarks import all_routines

        routine = all_routines()["valor-bard16-warlock2-fighter2-cme-turret-bracers-vorpal-dual-scimitar-paralyzed"]
        result = calculate_routine(routine)
        self.assertEqual(routine.category, "close_burst")
        self.assertEqual(routine.variant, "condition_ceiling")
        self.assertAlmostEqual(result.all_hit_damage, 1239.0)
        self.assertAlmostEqual(result.expected_damage, 876.96)

    def test_calibration_matrix_separates_item_ceiling_from_default(self) -> None:
        from dpr.benchmarks import all_routines

        rows = build_calibration_rows(all_routines())
        bracers = next(row for row in rows if row.routine == "Valor Bard16 Warlock2 Fighter2 CME Turret Bracers Dual Scimitar")
        default_dual = next(row for row in rows if row.routine == "Valor Bard16 Warlock2 Fighter2 CME Turret Dual Scimitar")

        self.assertEqual(bracers.variant, "item_ceiling")
        self.assertEqual(bracers.default_calibrated_rank, "-")
        self.assertNotEqual(bracers.ceiling_rank, "-")
        self.assertEqual(default_dual.variant, "default")
        self.assertEqual(default_dual.default_calibrated_rank, "-")
        self.assertNotEqual(default_dual.ceiling_rank, "-")

    def test_calibration_matrix_excludes_vex_rows(self) -> None:
        from dpr.benchmarks import all_routines

        rows = build_calibration_rows(all_routines())
        names = {row.routine for row in rows}
        self.assertNotIn("Valor Bard16 Warlock2 Fighter2 CME Turret Shortbow Battle Magic Prior Vex", names)
        self.assertNotIn("Eldritch Knight 20 Rapier Shield Dueling Vex Surge", names)

    def test_updated_fighter_routines_replace_old_cases(self) -> None:
        from dpr.benchmarks import all_routines

        routines = all_routines()
        self.assertIn("champion-20-polearm-gwf-gwm-pam", routines)
        self.assertIn("battle-master-20-polearm-gwf-gwm-pam", routines)
        self.assertIn("eldritch-knight-20-polearm-gwf-gwm-pam-cme4-true-strike", routines)
        self.assertIn("champion-20-vorpal-polearm-cme4", routines)
        self.assertIn("champion-20-vorpal-polearm-cme4-paralyzed", routines)
        self.assertIn("eldritch-knight-20-vorpal-greatsword-cme4-bracers-booming-blade", routines)
        self.assertIn("eldritch-knight-20-vorpal-greatsword-cme4-bracers-booming-blade-paralyzed", routines)
        self.assertNotIn("eldritch-knight-20-polearm-spirit-shroud", routines)
        self.assertNotIn("eldritch-knight-20-rapier-shield-dueling-vex-surge", routines)

    def test_fighter_vorpal_item_ceiling_paralyzed_cases(self) -> None:
        from dpr.benchmarks import all_routines

        routines = all_routines()
        champion = routines["champion-20-vorpal-polearm-cme4-paralyzed"]
        ek = routines["eldritch-knight-20-vorpal-greatsword-cme4-bracers-booming-blade-paralyzed"]

        champion_result = calculate_routine(champion)
        ek_result = calculate_routine(ek)
        self.assertEqual(champion.variant, "condition_ceiling")
        self.assertEqual(ek.variant, "condition_ceiling")
        self.assertAlmostEqual(champion_result.all_hit_damage, 419.6)
        self.assertAlmostEqual(champion_result.expected_damage, 393.24444652121724)
        self.assertAlmostEqual(ek_result.all_hit_damage, 527.25)
        self.assertAlmostEqual(ek_result.expected_damage, 476.415)

    def test_flat_fighter_vorpal_item_ceiling_cases(self) -> None:
        from dpr.benchmarks import all_routines

        routines = all_routines()
        fighter = routines["fighter-20-vorpal-polearm-cme4"]
        fighter_paralyzed = routines["fighter-20-vorpal-polearm-cme4-paralyzed"]
        champion = routines["champion-20-vorpal-polearm-cme4"]

        fighter_result = calculate_routine(fighter)
        fighter_paralyzed_result = calculate_routine(fighter_paralyzed)
        champion_result = calculate_routine(champion)
        self.assertEqual(fighter.variant, "item_ceiling")
        self.assertEqual(fighter_paralyzed.variant, "condition_ceiling")
        self.assertEqual(len(fighter.miss_reroll_events), 0)
        self.assertEqual(len(champion.miss_reroll_events), 1)
        self.assertAlmostEqual(fighter_result.expected_damage, 212.1574995793746)
        self.assertAlmostEqual(fighter_paralyzed_result.expected_damage, 371.14725)
        self.assertGreater(champion_result.expected_damage, fighter_result.expected_damage)
        self.assertTrue(any("level-4 variant" in note for note in fighter.notes))
        self.assertTrue(any("multiple copies" in note for note in fighter.notes))

    def test_champion_heroic_inspiration_reroll_is_modeled(self) -> None:
        from dpr.benchmarks import all_routines

        routine = all_routines()["champion-20-polearm-gwf-gwm-pam"]
        result = calculate_routine(routine)
        self.assertEqual(len(routine.miss_reroll_events), 1)
        self.assertAlmostEqual(result.all_hit_damage, 158.05)
        self.assertAlmostEqual(result.expected_damage, 125.91125564049145)

    def test_gwm_applies_to_attack_action_not_bonus_action(self) -> None:
        from dpr.benchmarks import all_routines

        champion = all_routines()["champion-20-polearm-gwf-gwm-pam"]
        self.assertEqual(champion.events[0].flat_damage, 11)
        self.assertEqual(champion.events[1].flat_damage, 11)
        self.assertEqual(champion.events[2].flat_damage, 5)

        ek_extreme = all_routines()["eldritch-knight-20-vorpal-greatsword-cme4-bracers-booming-blade"]
        self.assertEqual(ek_extreme.events[0].flat_damage, 14)
        self.assertEqual(ek_extreme.events[1].flat_damage, 14)
        self.assertEqual(ek_extreme.events[2].flat_damage, 8)

    def test_ek_cantrip_sources_are_separated(self) -> None:
        from dpr.benchmarks import all_routines

        ordinary = all_routines()["eldritch-knight-20-polearm-gwf-gwm-pam-cme4-true-strike"]
        extreme = all_routines()["eldritch-knight-20-vorpal-greatsword-cme4-bracers-booming-blade"]

        self.assertTrue(any("True Strike" in event.name for event in ordinary.events))
        self.assertFalse(any("Booming Blade" in event.name for event in ordinary.events))
        self.assertTrue(any("Booming Blade" in event.name for event in extreme.events))
        self.assertFalse(any("True Strike" in event.name for event in extreme.events))
        self.assertTrue(any("movement damage is excluded" in note for note in extreme.notes))


if __name__ == "__main__":
    unittest.main()
