from __future__ import annotations

import unittest

from dpr.benchmarks import all_routines
from dpr.base_class_benchmarks import CALIBRATION_LEVELS, base_class_routines
from dpr.core import (
    ActionRound,
    AttackEvent,
    DamageDice,
    DamageRoutine,
    DirectDamageEvent,
    ExecutionLedger,
    FirstHitAdvantageSequenceEvent,
    FirstHitRiderEvent,
    HitPoolDamageEvent,
    MissAdvantageSequenceEvent,
    ResourceUse,
    SaveEvent,
    VexAttackProfile,
    VexFirstHitRider,
    VexSequenceEvent,
    VexSequenceRound,
    audit_routine,
    build_calibration_rows,
    calculate_routine,
    rank_routine,
)


def _execution(
    *,
    damage_rounds: int = 1,
    rounds: tuple[ActionRound, ...] | None = None,
    precombat_setup_rounds: int = 0,
    combat_setup_rounds: int = 0,
    resource_uses: tuple[ResourceUse, ...] = (),
) -> ExecutionLedger:
    if rounds is None:
        rounds = tuple(
            ActionRound(
                phase="combat",
                round_number=round_number,
                actions=("Damage action",),
                action_types=("attack",),
            )
            for round_number in range(1, damage_rounds + 1)
        )
    return ExecutionLedger(
        rounds=rounds,
        precombat_setup_rounds=precombat_setup_rounds,
        combat_setup_rounds=combat_setup_rounds,
        damage_rounds=damage_rounds,
        preparation_time="none",
        duration="one audited routine",
        resource_uses=resource_uses,
        target_access="Target is in melee reach for every modeled attack.",
        failure_points=("The routine fails if target access is lost.",),
    )


def _routine(
    name: str,
    *,
    events: tuple[AttackEvent, ...] = (),
    save_events: tuple[SaveEvent, ...] = (),
    direct_events: tuple[DirectDamageEvent, ...] = (),
    vex_sequence_events: tuple[VexSequenceEvent, ...] = (),
    first_hit_rider_events: tuple[FirstHitRiderEvent, ...] = (),
    first_hit_advantage_events: tuple[FirstHitAdvantageSequenceEvent, ...] = (),
    miss_advantage_sequence_events: tuple[MissAdvantageSequenceEvent, ...] = (),
    hit_pool_events: tuple[HitPoolDamageEvent, ...] = (),
    burst_window: str = "cold_start",
    variant: str = "default",
    execution: ExecutionLedger | None = None,
    ex_realized: bool = False,
    ex_impact: str = "",
) -> DamageRoutine:
    return DamageRoutine(
        name=name,
        level=1,
        category="close_burst",
        events=events,
        save_events=save_events,
        direct_events=direct_events,
        vex_sequence_events=vex_sequence_events,
        first_hit_rider_events=first_hit_rider_events,
        first_hit_advantage_events=first_hit_advantage_events,
        miss_advantage_sequence_events=miss_advantage_sequence_events,
        hit_pool_events=hit_pool_events,
        burst_window=burst_window,
        recovery="at_will",
        range_band="5 feet",
        setup="none",
        variant=variant,
        execution=execution if execution is not None else _execution(),
        ex_realized=ex_realized,
        ex_impact=ex_impact,
    )


def _audit_errors(routine: DamageRoutine) -> tuple[str, ...]:
    return tuple(issue.message for issue in audit_routine(routine) if issue.severity == "error")


class DprExecutionAuditTests(unittest.TestCase):
    def test_base_class_inventory_has_full_sustained_and_horizontal_peer_coverage(self) -> None:
        expected_classes = {
            "Artificer",
            "Barbarian",
            "Bard",
            "Cleric",
            "Druid",
            "Fighter",
            "Monk",
            "Paladin",
            "Ranger",
            "Rogue",
            "Sorcerer",
            "Warlock",
            "Wizard",
        }
        routines = base_class_routines()
        self.assertEqual(len(routines), 179)
        self.assertEqual(len({routine.name for routine in routines}), len(routines))
        default_routines = tuple(routine for routine in routines if routine.variant == "default")
        self.assertEqual(len(default_routines), 177)
        primary_defaults = tuple(
            routine for routine in default_routines if routine.calibration_role == "primary"
        )
        self.assertEqual(len(primary_defaults), 176)
        foresight_peak = tuple(
            routine
            for routine in default_routines
            if routine.name.startswith("Warlock 17 Foresight Prestart")
        )
        self.assertEqual(len(foresight_peak), 1)
        self.assertEqual(foresight_peak[0].calibration_role, "peak_only")
        shapechange_ceilings = tuple(
            routine
            for routine in routines
            if routine.name.endswith("Shapechange Adult Gold Dragon Three-Round Conditional Ceiling")
        )
        self.assertEqual(len(shapechange_ceilings), 2)
        self.assertEqual({routine.option_name for routine in shapechange_ceilings}, {"Druid", "Wizard"})
        self.assertTrue(all(routine.variant == "condition_ceiling" for routine in shapechange_ceilings))
        self.assertTrue(all(routine.exclude_from_calibration for routine in shapechange_ceilings))

        for level in CALIBRATION_LEVELS:
            with self.subTest(level=level):
                sustained = {
                    routine.option_name
                    for routine in routines
                    if routine.level == level and routine.category == "ranged_sustained"
                }
                self.assertEqual(sustained, expected_classes)
                self.assertEqual(
                    sum(routine.level == level and routine.category == "ranged_burst" for routine in routines),
                    4,
                )
                self.assertEqual(
                    sum(routine.level == level and routine.category == "close_aoe" for routine in routines),
                    3,
                )
                self.assertEqual(
                    sum(routine.level == level and routine.category == "ranged_aoe" for routine in routines),
                    2,
                )

    def test_monk_close_routes_pay_bonus_action_and_focus_costs(self) -> None:
        routines = {routine.name: routine for routine in base_class_routines()}
        sustained_expected = {4: 9.35, 5: 15.975, 11: 18.9375, 17: 21.675}
        flurry_expected = {4: 14.025, 5: 21.3, 11: 30.25, 17: 30.375}
        for level in CALIBRATION_LEVELS:
            with self.subTest(level=level):
                sustained = routines[f"Monk {level} Unarmed Bonus Unarmed Strike Sustained"]
                flurry = routines[f"Monk {level} Unarmed Flurry of Blows Burst"]
                self.assertAlmostEqual(calculate_routine(sustained).expected_damage, sustained_expected[level])
                self.assertAlmostEqual(calculate_routine(flurry).expected_damage, flurry_expected[level])
                self.assertEqual(sustained.execution.rounds[0].bonus_actions, ("Bonus Unarmed Strike",))
                self.assertEqual(flurry.execution.rounds[0].bonus_actions, ("Flurry of Blows",))
                self.assertEqual(len(sustained.execution.resource_uses), 0)
                self.assertEqual(flurry.execution.resource_uses[0].amount, 1)
                self.assertEqual(flurry.execution.resource_uses[0].available, level)

    def test_paladin_close_routes_pay_setup_slot_and_build_costs(self) -> None:
        routines = {routine.name: routine for routine in base_class_routines()}
        expected_steady_state = {4: 12.5125, 5: 26.225, 11: 34.75625, 17: 38.1625}
        for level in CALIBRATION_LEVELS:
            with self.subTest(level=level):
                routine = routines[f"Paladin {level} Greatsword GWF GWM Divine Favor Three-Round Sustained"]
                result = calculate_routine(routine)
                self.assertAlmostEqual(result.steady_state_dpr, expected_steady_state[level])
                self.assertEqual(routine.execution.rounds[0].bonus_actions, ("Cast Divine Favor",))
                self.assertEqual(routine.execution.damage_rounds, 3)
                self.assertFalse(routine.execution.concentration)
                self.assertEqual(routine.execution.resource_uses[0].amount, 1)
                self.assertIn("Great Weapon Master feat", routine.resources)

    def test_paladin_vex_nick_routes_model_exact_order_bonus_action_and_slot_cost(self) -> None:
        routines = {routine.name: routine for routine in base_class_routines()}
        at_will_expected = {
            4: 16.18001,
            5: 22.398480284928,
            11: 37.91578615089967,
            17: 39.3834359808,
        }
        divine_favor_expected = {
            4: 19.07688,
            5: 27.4517242752,
            11: 41.264700303599895,
            17: 42.8625556,
        }
        for level in CALIBRATION_LEVELS:
            with self.subTest(level=level):
                at_will = routines[
                    f"Paladin {level} Vex Shortsword Nick Scimitar Dual Wielder At-Will Three-Round Sustained"
                ]
                divine_favor = routines[
                    f"Paladin {level} Vex Shortsword Nick Scimitar Dual Wielder Divine Favor Three-Round Sustained"
                ]
                at_will_result = calculate_routine(at_will)
                divine_favor_result = calculate_routine(divine_favor)

                self.assertAlmostEqual(at_will_result.setup_amortized_dpr, at_will_expected[level])
                self.assertAlmostEqual(
                    divine_favor_result.setup_amortized_dpr,
                    divine_favor_expected[level],
                )
                self.assertEqual(
                    [round_result.count for round_result in at_will_result.vex_sequence_events[0].rounds],
                    [3, 3, 3] if level == 4 else [4, 4, 4],
                )
                self.assertEqual(
                    [round_result.count for round_result in divine_favor_result.vex_sequence_events[0].rounds],
                    [2, 3, 3] if level == 4 else [3, 4, 4],
                )
                self.assertEqual(
                    at_will.execution.rounds[0].bonus_actions,
                    ("Dual Wielder shortsword attack",),
                )
                self.assertEqual(
                    divine_favor.execution.rounds[0].bonus_actions,
                    ("Cast Divine Favor",),
                )
                self.assertEqual(
                    divine_favor.execution.rounds[1].bonus_actions,
                    ("Dual Wielder shortsword attack",),
                )
                self.assertEqual(len(at_will.execution.resource_uses), 0)
                self.assertEqual(divine_favor.execution.resource_uses[0].amount, 1)
                self.assertEqual(divine_favor.execution.resource_uses[0].kind, "spell_slot")
                self.assertFalse(divine_favor.execution.concentration)

    def test_paladin_divine_smite_burst_is_first_hit_conditional_and_uses_one_resource(self) -> None:
        routines = {routine.name: routine for routine in base_class_routines()}
        expected_damage = {4: 16.7375, 5: 35.30875, 11: 46.815, 17: 54.29375}
        slot_levels = {4: 1, 5: 2, 11: 3, 17: 5}
        expected_resource_kinds = {4: "feature", 5: "spell_slot", 11: "spell_slot", 17: "spell_slot"}
        expected_available = {4: 1, 5: 2, 11: 3, 17: 1}
        for level in CALIBRATION_LEVELS:
            with self.subTest(level=level):
                slot_level = slot_levels[level]
                routine = routines[
                    f"Paladin {level} Greatsword GWF GWM Divine Smite{slot_level} Cold-Start Burst"
                ]
                result = calculate_routine(routine)
                resource = routine.execution.resource_uses[0]

                self.assertAlmostEqual(result.expected_damage, expected_damage[level])
                self.assertEqual(len(result.first_hit_rider_events), 1)
                self.assertLessEqual(result.first_hit_rider_events[0].trigger_chance, 1)
                self.assertEqual(
                    routine.execution.rounds[0].bonus_actions,
                    ("Cast Divine Smite immediately after the first hit",),
                )
                self.assertEqual(resource.kind, expected_resource_kinds[level])
                self.assertEqual(resource.available, expected_available[level])
                self.assertEqual(resource.amount, 1)
                self.assertFalse(routine.execution.concentration)
                self.assertTrue(any("all weapon attacks miss" in point for point in routine.execution.failure_points))

    def test_ranger_vex_nick_hunters_mark_routes_pay_bonus_action_concentration_and_build_costs(self) -> None:
        routines = {routine.name: routine for routine in base_class_routines()}
        expected_setup_amortized = {
            4: 21.05401333333333,
            5: 30.30102436053333,
            11: 31.656357053294744,
            17: 39.4625,
        }
        expected_free_casts = {4: 2, 5: 3, 11: 4, 17: 6}
        for level in CALIBRATION_LEVELS:
            with self.subTest(level=level):
                routine = routines[
                    f"Ranger {level} Vex Shortsword Nick Scimitar Dual Wielder Hunter's Mark Three-Round Sustained"
                ]
                result = calculate_routine(routine)
                resource = routine.execution.resource_uses[0]

                self.assertAlmostEqual(
                    result.setup_amortized_dpr,
                    expected_setup_amortized[level],
                )
                self.assertEqual(
                    routine.execution.rounds[0].bonus_actions,
                    ("Cast Hunter's Mark with Favored Enemy",),
                )
                self.assertEqual(
                    routine.execution.rounds[1].bonus_actions,
                    ("Dual Wielder shortsword attack",),
                )
                self.assertEqual(routine.execution.combat_setup_rounds, 1)
                self.assertEqual(routine.execution.damage_rounds, 3)
                self.assertTrue(routine.execution.concentration)
                self.assertEqual(resource.amount, 1)
                self.assertEqual(resource.available, expected_free_casts[level])
                self.assertEqual(resource.kind, "feature")
                self.assertIn("Dual Wielder feat", routine.resources)
                self.assertIn("Two-Weapon Fighting style", routine.resources)

                if level == 4:
                    self.assertEqual(
                        [round_result.count for round_result in result.vex_sequence_events[0].rounds],
                        [2, 3, 3],
                    )
                elif level < 17:
                    sequence = result.vex_sequence_events[0]
                    self.assertEqual(
                        [round_result.count for round_result in sequence.rounds],
                        [3, 4, 4],
                    )
                    self.assertEqual(
                        sequence.rounds[1].sequence_without_vex,
                        ("vex", "other", "vex", "vex"),
                    )
                    self.assertEqual(
                        sequence.rounds[1].sequence_with_vex,
                        ("vex", "vex", "other", "vex"),
                    )
                else:
                    self.assertEqual(len(result.vex_sequence_events), 0)
                    self.assertEqual([event.count for event in result.events], [3, 4, 4])
                    self.assertTrue(all(event.advantage == "advantage" for event in routine.events))

    def test_rogue_routes_pay_steady_aim_or_three_weapon_dual_wielder_costs(self) -> None:
        routines = {routine.name: routine for routine in base_class_routines()}
        ranged_expected = {
            4: (13.20375, "A+"),
            5: (16.485, "A"),
            11: (26.541875, "A"),
            17: (37.0125, "A-"),
        }
        melee_expected = {
            4: (17.57675, "S-"),
            5: (21.12575, "A+"),
            11: (31.72246875, "A"),
            17: (43.01975, "A"),
        }
        for level in CALIBRATION_LEVELS:
            with self.subTest(level=level):
                ranged = routines[f"Rogue {level} Steady Aim Shortbow Sustained"]
                melee = routines[
                    f"Rogue {level} Vex Nick Dual Wielder Ally Sneak Attack Sustained"
                ]
                ranged_result = calculate_routine(ranged)
                melee_result = calculate_routine(melee)
                sequence = melee_result.vex_sequence_events[0]
                sequence_model = melee.vex_sequence_events[0]

                self.assertAlmostEqual(ranged_result.expected_damage, ranged_expected[level][0])
                self.assertEqual(rank_routine(ranged).rank_pressure, ranged_expected[level][1])
                self.assertEqual(ranged.execution.rounds[0].bonus_actions, ("Steady Aim",))
                self.assertIn("Speed becomes 0", ranged.execution.rounds[0].movement)
                self.assertEqual(ranged.execution.rounds[0].reactions, ())
                self.assertIn("no source of Disadvantage", ranged.execution.target_access)
                self.assertTrue(
                    any(
                        "cancels Steady Aim's Advantage" in failure
                        for failure in ranged.execution.failure_points
                    )
                )

                self.assertAlmostEqual(melee_result.expected_damage, melee_expected[level][0])
                self.assertEqual(rank_routine(melee).rank_pressure, melee_expected[level][1])
                self.assertEqual(sequence.count, 3)
                self.assertEqual(
                    sequence.rounds[0].sequence_without_vex,
                    ("Vex shortsword", "Nick scimitar", "Dual Wielder rapier"),
                )
                self.assertEqual(
                    [profile.flat_damage for profile in sequence_model.attack_profiles],
                    [4 if level < 8 else 5, 0, 0],
                )
                self.assertEqual(
                    [profile.damage[0].sides for profile in sequence_model.attack_profiles],
                    [6, 6, 8],
                )
                self.assertEqual(
                    melee.execution.rounds[0].bonus_actions,
                    ("Dual Wielder rapier extra attack",),
                )
                self.assertEqual(melee.execution.rounds[0].reactions, ())
                self.assertEqual(len(melee.execution.resource_uses), 0)
                self.assertIn(
                    "three physical weapons: shortsword, scimitar, rapier",
                    melee.resources,
                )
                self.assertIn(
                    "Rogue's non-incapacitated allies",
                    melee.execution.target_access,
                )
                self.assertNotIn(
                    "another non-incapacitated enemy",
                    melee.execution.target_access,
                )
                self.assertIsNotNone(sequence_model.first_hit_rider)
                self.assertEqual(
                    sequence_model.first_hit_rider.damage[0].count,
                    (level + 1) // 2,
                )
                self.assertLessEqual(sequence.first_hit_rider_expected_triggers, 1.0)
                self.assertGreater(sequence.first_hit_rider_expected_damage, 0.0)

    def test_sorcerer_routes_itemize_cold_start_spell_choices_actions_and_every_resource(self) -> None:
        routines = {routine.name: routine for routine in base_class_routines()}
        sorcerer_routines = tuple(routine for routine in routines.values() if routine.option_name == "Sorcerer")
        self.assertEqual(len(sorcerer_routines), 36)
        self.assertTrue(all(not _audit_errors(routine) for routine in sorcerer_routines))
        self.assertTrue(all(routine.execution.preparation_time != "none" for routine in sorcerer_routines))

        spellfire_expected = {
            4: (2, 20.625, "A"),
            5: (3, 30.9375, "A"),
            11: (6, 59.07, "A"),
            17: (9, 83.9025, "A-"),
        }
        close_aoe_expected = {
            4: (21.6, "B+"),
            5: (16.8, "B"),
            11: (33.6, "B"),
            17: (50.4, "B"),
        }
        shadow_expected = {
            4: (2, 5.95, "B+"),
            5: (3, 8.425, "B"),
            11: (5, 9.4, "C"),
            17: (7, 12.15, "D"),
        }
        quickened_expected = {
            4: (4, (1, 2, 2), 12.63125, "A+"),
            5: (4, (1, 2, 2), 18.1, "A"),
            11: (4, (1, 2, 2), 24.384375, "A"),
            17: (4, (1, 2, 2), 30.4375, "B+"),
        }
        slot_levels = {4: 2, 5: 3, 11: 6, 17: 9}
        for level in CALIBRATION_LEVELS:
            with self.subTest(level=level):
                slot_level = slot_levels[level]
                spellfire = routines[
                    f"Sorcerer {level} Innate Sorcery Spellfire Flare (咒火闪焰) {slot_level} Cold Start"
                ]
                spellfire_result = calculate_routine(spellfire)
                self.assertEqual(spellfire.events[0].count, spellfire_expected[level][0])
                self.assertEqual(spellfire.events[0].advantage, "advantage")
                self.assertAlmostEqual(spellfire_result.scored_dpr, spellfire_expected[level][1])
                self.assertEqual(rank_routine(spellfire).rank_pressure, spellfire_expected[level][2])
                self.assertEqual(spellfire.execution.rounds[0].bonus_actions, ("Activate Innate Sorcery",))
                self.assertEqual(
                    [resource.kind for resource in spellfire.execution.resource_uses],
                    ["feature", "spell_slot"],
                )
                self.assertFalse(spellfire.execution.concentration)

                if level == 4:
                    close_aoe = routines["Sorcerer 4 Innate Sorcery Thunderwave 2 Cold Start"]
                    self.assertFalse(close_aoe.execution.concentration)
                    self.assertEqual(len(close_aoe.execution.rounds), 1)
                else:
                    close_aoe = routines[
                        f"Sorcerer {level} Innate Sorcery Cacophonic Shield (噪鸣护盾) {slot_level} Three-Round Close AoE"
                    ]
                    self.assertTrue(close_aoe.execution.concentration)
                    self.assertEqual(len(close_aoe.execution.rounds), 3)
                    self.assertEqual([event.target_count for event in close_aoe.save_events], [2, 2, 2])
                    self.assertEqual(
                        [event.round_number for event in close_aoe.save_events],
                        [1, 2, 3],
                    )
                self.assertAlmostEqual(calculate_routine(close_aoe).scored_dpr, close_aoe_expected[level][0])
                self.assertEqual(rank_routine(close_aoe).rank_pressure, close_aoe_expected[level][1])
                self.assertEqual(close_aoe.execution.rounds[0].bonus_actions, ("Activate Innate Sorcery",))

                shadow_slot = shadow_expected[level][0]
                shadow = routines[
                    f"Sorcerer {level} Shadow Blade (幽影刃) {shadow_slot} Three-Round Melee"
                ]
                self.assertAlmostEqual(calculate_routine(shadow).scored_dpr, shadow_expected[level][1])
                self.assertEqual(rank_routine(shadow).rank_pressure, shadow_expected[level][2])
                self.assertTrue(shadow.execution.concentration)
                self.assertEqual(shadow.events[0].attack_bonus, 2 + (2 + (level - 1) // 4))
                self.assertTrue(all(event.advantage == "normal" for event in shadow.events))
                self.assertEqual(shadow.execution.rounds[0].bonus_actions, (f"Cast Shadow Blade (幽影刃) with a level-{shadow_slot} slot",))
                self.assertFalse(any(resource.pool == "Sorcery Points" for resource in shadow.execution.resource_uses))

                for ranged, weapon, category in (
                    (False, "Greatclub", "close_sustained"),
                    (True, "Light Crossbow", "ranged_sustained"),
                ):
                    quickened = routines[
                        f"Sorcerer {level} Innate Sorcery Quickened True Strike {weapon} Three-Round {'Ranged' if ranged else 'Melee'}"
                    ]
                    spend, attack_counts, expected_dpr, expected_rank = quickened_expected[level]
                    self.assertEqual(quickened.category, category)
                    self.assertEqual(tuple(event.count for event in quickened.events), attack_counts)
                    self.assertAlmostEqual(calculate_routine(quickened).scored_dpr, expected_dpr)
                    self.assertEqual(rank_routine(quickened).rank_pressure, expected_rank)
                    self.assertTrue(all(event.advantage == "advantage" for event in quickened.events))
                    self.assertEqual(
                        sum(
                            resource.amount
                            for resource in quickened.execution.resource_uses
                            if resource.pool == "Sorcery Points"
                        ),
                        spend,
                    )
                    self.assertFalse(quickened.execution.concentration)
                    self.assertTrue(any(resource.name == "Innate Sorcery" for resource in quickened.execution.resource_uses))
                    self.assertEqual(quickened.execution.rounds[0].bonus_actions, ("Activate Innate Sorcery",))
                    if ranged:
                        self.assertEqual(
                            sum(
                                resource.amount
                                for resource in quickened.execution.resource_uses
                                if resource.pool == "carried crossbow bolts"
                            ),
                            sum(attack_counts),
                        )

        guise_expected = {
            (11, False): (18.08333333333333, "B+"),
            (11, True): (16.416666666666664, "B+"),
            (17, False): (20.35, "C"),
            (17, True): (18.616666666666664, "C"),
        }
        for level in (11, 17):
            for ranged, weapon in ((False, "Greatclub"), (True, "Shortbow")):
                with self.subTest(level=level, guise_weapon=weapon):
                    guise = routines[
                        f"Sorcerer {level} Tasha's Otherworldly Guise (塔莎超凡形态) {weapon} Three-Round {'Ranged' if ranged else 'Melee'}"
                    ]
                    self.assertAlmostEqual(calculate_routine(guise).scored_dpr, guise_expected[(level, ranged)][0])
                    self.assertEqual(rank_routine(guise).rank_pressure, guise_expected[(level, ranged)][1])
                    self.assertTrue(guise.execution.concentration)
                    self.assertEqual(guise.execution.rounds[0].bonus_actions, ("Cast Tasha's Otherworldly Guise (塔莎超凡形态) with a level-6 slot",))
                    self.assertEqual([event.count for event in guise.events], [2, 2, 1, 2, 1])
                    self.assertEqual(
                        sum(
                            resource.amount
                            for resource in guise.execution.resource_uses
                            if resource.pool == "Sorcery Points"
                        ),
                        4,
                    )
                    self.assertTrue(any(resource.kind == "spell_slot" for resource in guise.execution.resource_uses))
                    self.assertTrue(any("500 GP" in resource.name for resource in guise.execution.resource_uses))

        blade = routines[
            "Sorcerer 17 FRHoF Blade of Disaster (灾厄之刃) Fire Bolt Three-Round Close Spell Pressure"
        ]
        self.assertAlmostEqual(calculate_routine(blade).scored_dpr, 66.8)
        self.assertEqual(rank_routine(blade).rank_pressure, "S-")
        self.assertTrue(blade.execution.concentration)
        self.assertEqual([event.crit_min for event in blade.events[::2]], [18, 18, 18])
        self.assertEqual([event.count for event in blade.events], [2, 1, 2, 1, 2, 1])
        self.assertFalse(any(resource.name == "Innate Sorcery" for resource in blade.execution.resource_uses))

        capstone = routines[
            "Sorcerer 20 Arcane Apotheosis Quickened True Strike Greatclub Three-Round Melee"
        ]
        self.assertAlmostEqual(calculate_routine(capstone).scored_dpr, 27.4375)
        self.assertEqual(rank_routine(capstone).rank_pressure, "C")
        self.assertEqual([event.count for event in capstone.events], [1, 2, 2])
        self.assertTrue(all(event.advantage == "advantage" for event in capstone.events))
        self.assertEqual(capstone.execution.rounds[0].bonus_actions, ("Activate Innate Sorcery",))
        self.assertEqual(len(capstone.execution.resource_uses), 1)
        self.assertEqual(capstone.execution.resource_uses[0].name, "Innate Sorcery")

    def test_warlock_routes_expose_invocations_setup_slots_and_smite_prone_order(self) -> None:
        routines = {routine.name: routine for routine in base_class_routines()}
        warlock_routines = tuple(routine for routine in routines.values() if routine.option_name == "Warlock")
        self.assertEqual(len(warlock_routines), 29)
        self.assertTrue(all(not _audit_errors(routine) for routine in warlock_routines))

        at_will_eb = {4: 5.975, 5: 11.95, 11: 18.9375, 17: 26.3}
        hex_eb = {4: 8.25, 5: 16.5, 11: 25.5, 17: 35.4}
        blade_attacks = {4: 1, 5: 2, 11: 2, 17: 3}
        blade_at_will = {4: 6.95, 5: 15.0, 11: 19.4184375, 17: 36.999}
        spirit = {5: 20.4, 11: 29.7684375, 17: 54.549}
        smite = {5: 26.514208333333333, 11: 45.59083333333333, 17: 81.64375}
        smite_rounds = {5: 1, 11: 2, 17: 3}
        pact_slots = {5: 2, 11: 3, 17: 4}
        for level in CALIBRATION_LEVELS:
            with self.subTest(level=level):
                at_will = routines[f"Warlock {level} Agonizing Eldritch Blast Three-Round At-Will"]
                marked = routines[f"Warlock {level} Hex Agonizing Eldritch Blast Three-Round Sustained"]
                true_strike = routines[f"Warlock {level} Agonizing True Strike Pact Longsword Three-Round Melee"]
                blade = routines[f"Warlock {level} Pact Blade GWM Greatsword At-Will Three-Round"]
                self.assertAlmostEqual(calculate_routine(at_will).scored_dpr, at_will_eb[level])
                self.assertAlmostEqual(calculate_routine(marked).scored_dpr, hex_eb[level])
                self.assertEqual(marked.execution.rounds[0].bonus_actions, ("Cast Hex",))
                self.assertTrue(marked.execution.concentration)
                self.assertEqual(marked.execution.resource_uses[0].pool, "Pact Magic slots")
                self.assertEqual(len(at_will.execution.resource_uses), 0)
                self.assertEqual(len(true_strike.events), 3)
                self.assertTrue(any("direct text reading" in note for note in true_strike.notes))
                self.assertTrue(any("Magic action" in note for note in true_strike.notes))
                self.assertEqual(tuple(event.count for event in blade.events), (blade_attacks[level],) * 3)
                self.assertAlmostEqual(calculate_routine(blade).scored_dpr, blade_at_will[level])
                self.assertTrue(any("no usable mastery" in note for note in blade.notes))
                self.assertTrue(any("Strength 13" in note for note in blade.notes))

                if level >= 5:
                    spirit_route = routines[
                        f"Warlock {level} Pact Blade GWM Greatsword Spirit Shroud Cold Start Three-Round"
                    ]
                    smite_route = routines[
                        f"Warlock {level} Pact Blade GWM Spirit Shroud plus Eldritch Smite Slot-Dump Three-Round Cold Start"
                    ]
                    self.assertAlmostEqual(calculate_routine(spirit_route).scored_dpr, spirit[level])
                    self.assertEqual(spirit_route.execution.rounds[0].bonus_actions[0].split()[0], "Cast")
                    self.assertTrue(spirit_route.execution.concentration)
                    self.assertAlmostEqual(calculate_routine(smite_route).scored_dpr, smite[level])
                    self.assertEqual(len(smite_route.first_hit_advantage_events), smite_rounds[level])
                    self.assertTrue(all(event.count == blade_attacks[level] for event in smite_route.first_hit_advantage_events))
                    self.assertEqual(
                        sum(resource.amount for resource in smite_route.execution.resource_uses if resource.pool == "Pact Magic slots"),
                        pact_slots[level],
                    )
                    self.assertEqual(
                        [resource.kind for resource in smite_route.execution.resource_uses],
                        ["spell_slot", *(["feature"] * smite_rounds[level])],
                    )
                    self.assertTrue(any("larger than Huge" in point for point in smite_route.execution.failure_points))
                    self.assertTrue(any("not within 5 feet" in point for point in smite_route.execution.failure_points))

        hex_blade = routines["Warlock 5 Pact Blade GWM Greatsword Hex Cold Start Three-Round"]
        hex_smite = routines["Warlock 5 Pact Blade GWM Hex plus Eldritch Smite Slot-Dump Three-Round Cold Start"]
        self.assertAlmostEqual(calculate_routine(hex_blade).scored_dpr, 19.2)
        self.assertAlmostEqual(calculate_routine(hex_smite).scored_dpr, 25.260125)

        blade_12 = routines["Warlock 12 Pact Blade GWM Greatsword At-Will Three-Round"]
        spirit_12 = routines["Warlock 12 Pact Blade GWM Greatsword Spirit Shroud Cold Start Three-Round"]
        smite_12 = routines["Warlock 12 Pact Blade GWM Spirit Shroud plus Eldritch Smite Slot-Dump Three-Round Cold Start"]
        self.assertTrue(all(event.count == 3 for event in blade_12.events))
        self.assertAlmostEqual(calculate_routine(spirit_12).scored_dpr, 50.949)
        self.assertAlmostEqual(calculate_routine(smite_12).scored_dpr, 66.43541666666667)

        foresight = routines["Warlock 17 Foresight Prestart Pact Blade GWM Spirit Shroud Three-Round Peak"]
        foresight_result = calculate_routine(foresight)
        self.assertEqual(foresight.calibration_role, "peak_only")
        self.assertEqual(foresight.execution.precombat_setup_rounds, 10)
        self.assertEqual(len([row for row in foresight.execution.rounds if row.phase == "precombat"]), 10)
        self.assertTrue(all(event.advantage == "advantage" for event in foresight.events))
        self.assertIsNone(foresight_result.cold_start_dpr)
        self.assertAlmostEqual(foresight_result.scored_dpr, 76.61025)
        self.assertEqual(rank_routine(foresight).rank_pressure, "S-")

    def test_wizard_close_routes_pay_actions_slots_components_and_prestart_costs(self) -> None:
        routines = {routine.name: routine for routine in base_class_routines()}
        wizard_routines = tuple(routine for routine in routines.values() if routine.option_name == "Wizard")
        self.assertEqual(len(wizard_routines), 24)
        self.assertTrue(all(not _audit_errors(routine) for routine in wizard_routines))

        true_strike_dpr = {4: 5.325, 5: 7.6, 11: 10.0625, 17: 12.75}
        true_strike_rank = {4: "B", 5: "C", 11: "C", 17: "D"}
        shadow_dpr = {4: 5.95, 5: 8.425, 11: 9.4, 17: 12.15}
        shadow_rank = {4: "B+", 5: "B", 11: "C", 17: "D"}
        shadow_slot = {4: 2, 5: 3, 11: 5, 17: 7}
        for level in CALIBRATION_LEVELS:
            with self.subTest(level=level):
                true_strike = routines[
                    f"Wizard {level} True Strike Quarterstaff Three-Round Melee"
                ]
                self.assertAlmostEqual(calculate_routine(true_strike).scored_dpr, true_strike_dpr[level])
                self.assertEqual(rank_routine(true_strike).rank_pressure, true_strike_rank[level])
                self.assertEqual(len(true_strike.execution.resource_uses), 0)
                self.assertTrue(all(row.action_types == ("magic",) for row in true_strike.execution.rounds))
                self.assertTrue(any("worth at least 1 CP" in note for note in true_strike.notes))
                self.assertTrue(any("neither Extra Attack nor Weapon Mastery" in note for note in true_strike.notes))

                shadow = routines[
                    f"Wizard {level} Shadow Blade (幽影刃) {shadow_slot[level]} Three-Round Melee"
                ]
                self.assertAlmostEqual(calculate_routine(shadow).scored_dpr, shadow_dpr[level])
                self.assertEqual(rank_routine(shadow).rank_pressure, shadow_rank[level])
                self.assertEqual(
                    shadow.execution.rounds[0].bonus_actions,
                    (f"Cast Shadow Blade (幽影刃) with a level-{shadow_slot[level]} slot",),
                )
                self.assertTrue(shadow.execution.concentration)
                self.assertEqual(shadow.execution.resource_uses[0].kind, "spell_slot")
                self.assertTrue(all(event.advantage == "normal" for event in shadow.events))
                self.assertTrue(any("no listed monetary value" in note for note in shadow.notes))

        polymorph = routines[
            "Wizard 7 Polymorph (变形术) XMM Giant Ape (巨猿) Three-Round Cold-Start Melee"
        ]
        polymorph_result = calculate_routine(polymorph)
        self.assertAlmostEqual(polymorph_result.all_hit_damage, 90.0)
        self.assertAlmostEqual(polymorph_result.expected_damage, 59.55)
        self.assertAlmostEqual(polymorph_result.scored_dpr, 19.85)
        self.assertAlmostEqual(rank_routine(polymorph).percent_hp, 12.68370607028754)
        self.assertEqual(rank_routine(polymorph).rank_pressure, "A")
        self.assertEqual(polymorph.burst_window, "setup_amortized")
        self.assertEqual(polymorph.variant, "default")
        self.assertEqual(polymorph.calibration_role, "primary")
        self.assertFalse(polymorph.exclude_from_calibration)
        self.assertEqual(tuple(event.count for event in polymorph.events), (2, 2))
        self.assertEqual(tuple(event.round_number for event in polymorph.events), (2, 3))
        self.assertTrue(all(event.attack_bonus == 9 for event in polymorph.events))
        self.assertTrue(all(event.target_ac == 17.5 for event in polymorph.events))
        self.assertEqual(polymorph.execution.combat_setup_rounds, 1)
        self.assertEqual(polymorph.execution.damage_rounds, 3)
        self.assertTrue(polymorph.execution.concentration)
        self.assertEqual(
            [row.action_types for row in polymorph.execution.rounds],
            [("magic",), ("attack",), ("attack",)],
        )
        self.assertEqual(len(polymorph.execution.resource_uses), 1)
        self.assertEqual(polymorph.execution.resource_uses[0].kind, "spell_slot")
        self.assertEqual(polymorph.execution.resource_uses[0].available, 1)
        self.assertTrue(any("168 Temporary Hit Points" in note for note in polymorph.notes))
        self.assertTrue(any("AC 12" in note for note in polymorph.notes))
        self.assertTrue(any("cannot speak or cast spells" in note for note in polymorph.notes))
        self.assertTrue(any("merged gear" in note for note in polymorph.notes))
        self.assertTrue(any("15-by-15-foot" in note for note in polymorph.notes))
        self.assertTrue(any("10-foot" in note for note in polymorph.notes))
        self.assertTrue(any("choose to fail" in note for note in polymorph.notes))

        guise_dpr = {11: 11.375, 17: 11.85}
        guise_rank = {11: "C", 17: "D"}
        cme_dpr = {11: 60.0, 17: 119.99166666666667}
        cme_rank = {11: "A", 17: "A"}
        cme_counts = {11: (6, 6), 17: (9, 8)}
        for level in (11, 17):
            with self.subTest(level=level, route="guise"):
                guise = routines[
                    f"Wizard {level} Tasha's Otherworldly Guise (塔莎超凡形态) Quarterstaff Three-Round Melee"
                ]
                self.assertAlmostEqual(calculate_routine(guise).scored_dpr, guise_dpr[level])
                self.assertEqual(rank_routine(guise).rank_pressure, guise_rank[level])
                self.assertTrue(all(event.count == 2 for event in guise.events))
                self.assertEqual(
                    guise.execution.rounds[0].bonus_actions,
                    ("Cast Tasha's Otherworldly Guise (塔莎超凡形态) with a level-6 slot",),
                )
                self.assertTrue(guise.execution.concentration)
                self.assertEqual([resource.kind for resource in guise.execution.resource_uses], ["spell_slot", "item"])
                self.assertTrue(any("500 GP" in resource.name for resource in guise.execution.resource_uses))
                self.assertTrue(any("cannot replace" in note for note in guise.notes))

            with self.subTest(level=level, route="cme"):
                cme = next(
                    routine
                    for routine in wizard_routines
                    if routine.level == level
                    and routine.name.startswith(f"Wizard {level} CME")
                    and "Slot Dump" in routine.name
                )
                self.assertAlmostEqual(calculate_routine(cme).scored_dpr, cme_dpr[level])
                self.assertEqual(rank_routine(cme).rank_pressure, cme_rank[level])
                self.assertEqual(tuple(event.count for event in cme.events), cme_counts[level])
                self.assertEqual(tuple(event.round_number for event in cme.events), (2, 3))
                self.assertEqual(cme.execution.combat_setup_rounds, 1)
                self.assertEqual(cme.execution.damage_rounds, 3)
                self.assertTrue(cme.execution.concentration)
                self.assertEqual(
                    [resource.round_number for resource in cme.execution.resource_uses],
                    [1, 2, 3],
                )
                self.assertTrue(all(resource.kind == "spell_slot" for resource in cme.execution.resource_uses))
                self.assertTrue(any("three of the Wizard's highest daily slots" in note for note in cme.notes))

        shapechange = routines[
            "Wizard 17 Shapechange Adult Gold Dragon Three-Round Conditional Ceiling"
        ]
        self.assertAlmostEqual(calculate_routine(shapechange).scored_dpr, 84.0)
        self.assertEqual(rank_routine(shapechange).rank_pressure, "S")
        self.assertEqual(shapechange.variant, "condition_ceiling")
        self.assertTrue(shapechange.exclude_from_calibration)
        self.assertEqual([event.count for event in shapechange.events], [3, 6, 6])
        self.assertTrue(any("1,500" in resource.name for resource in shapechange.execution.resource_uses))

        all_wizard = tuple(
            routine
            for routine in all_routines().values()
            if routine.option_name in {"Wizard", "Wizard 20 Eldritch Blast Hex"}
            or routine.option_name.startswith("Wizard 20")
        )
        self.assertGreaterEqual(len(all_wizard), 25)
        prestarted = all_routines()["wizard-20-cme9-plus-scorching-ray8"]
        cold_start = all_routines()["wizard-20-cme9-plus-scorching-ray8-cold-start"]
        self.assertEqual(prestarted.calibration_role, "peak_only")
        self.assertEqual(prestarted.execution.precombat_setup_rounds, 1)
        self.assertAlmostEqual(calculate_routine(prestarted).scored_dpr, 173.25)
        self.assertEqual(rank_routine(prestarted).rank_pressure, "A+")
        self.assertEqual(cold_start.calibration_role, "primary")
        self.assertEqual(cold_start.execution.combat_setup_rounds, 1)
        self.assertAlmostEqual(calculate_routine(cold_start).scored_dpr, 86.625)
        self.assertEqual(rank_routine(cold_start).rank_pressure, "B+")

    def test_hunter_ranger_level_20_melee_rows_keep_peak_and_cold_start_ledgers_separate(self) -> None:
        routines = all_routines()
        prebuffed = routines["hunter-ranger-20-dual-wield-hunter's-mark"]
        cold_start = routines[
            "hunter-ranger-20-dual-wield-hunter's-mark-cold-start-(3-rounds)"
        ]
        prebuffed_result = calculate_routine(prebuffed)
        cold_start_result = calculate_routine(cold_start)

        self.assertAlmostEqual(prebuffed_result.expected_damage, 50.57513671875)
        self.assertAlmostEqual(cold_start_result.expected_damage, 140.2883203125)
        self.assertAlmostEqual(cold_start_result.setup_amortized_dpr, 46.7627734375)
        self.assertEqual(prebuffed.calibration_role, "peak_only")
        self.assertEqual(prebuffed.execution.precombat_setup_rounds, 1)
        self.assertEqual(cold_start.execution.precombat_setup_rounds, 0)
        self.assertEqual(cold_start.execution.combat_setup_rounds, 1)
        self.assertEqual(
            cold_start.execution.rounds[0].bonus_actions,
            ("Cast Hunter's Mark with Favored Enemy",),
        )
        self.assertEqual(
            cold_start.execution.rounds[1].bonus_actions,
            ("Dual Wielder shortsword attack",),
        )
        self.assertTrue(prebuffed.execution.concentration)
        self.assertTrue(cold_start.execution.concentration)
        self.assertEqual(prebuffed.execution.resource_uses[0].available, 6)
        self.assertEqual(cold_start.execution.resource_uses[0].available, 6)
        self.assertIn("already-wounded", prebuffed.execution.target_access)
        self.assertIn("already-wounded", cold_start.execution.target_access)

    def test_ranger_conjure_volley_records_one_spell_per_long_rest_preparation_limit(self) -> None:
        routines = {routine.name: routine for routine in base_class_routines()}
        routine = routines["Ranger 17 Conjure Volley 5 Cold Start"]

        self.assertIn("prepared-spell list", routine.execution.preparation_time)
        self.assertIn("replace only one prepared spell", routine.execution.preparation_time)
        self.assertTrue(any("does not rebuild its whole prepared list" in note for note in routine.notes))
        self.assertEqual(
            routine.execution.rounds[0].actions,
            ("Cast Conjure Volley with a level-5 slot",),
        )
        self.assertEqual(routine.execution.resource_uses[0].kind, "spell_slot")
        self.assertEqual(routine.execution.resource_uses[0].available, 1)

    def test_natural_20_damage_is_separate_from_expanded_and_automatic_critical_hits(self) -> None:
        cases = (
            ("normal", 20, False, 0.05),
            ("expanded", 18, False, 0.15),
            ("automatic", 20, True, 0.55),
        )
        for name, crit_min, crit_on_hit, expected_crit_chance in cases:
            with self.subTest(case=name):
                base_event = AttackEvent(
                    name="strike",
                    count=1,
                    attack_bonus=5,
                    damage=(DamageDice(1, 8),),
                    target_ac=15,
                    crit_min=crit_min,
                    crit_on_hit=crit_on_hit,
                )
                natural_20_event = AttackEvent(
                    name="strike",
                    count=1,
                    attack_bonus=5,
                    damage=(DamageDice(1, 8),),
                    target_ac=15,
                    crit_min=crit_min,
                    crit_on_hit=crit_on_hit,
                    natural_20_flat_damage=30,
                )
                base = calculate_routine(_routine(f"{name} base", events=(base_event,)))
                with_natural_20 = calculate_routine(
                    _routine(f"{name} natural 20", events=(natural_20_event,))
                )

                self.assertAlmostEqual(with_natural_20.events[0].crit_chance, expected_crit_chance)
                self.assertAlmostEqual(with_natural_20.events[0].natural_20_chance, 0.05)
                self.assertAlmostEqual(with_natural_20.expected_damage - base.expected_damage, 0.05 * 30)

    def test_hit_pool_doubles_on_critical_hits_and_supports_heterogeneous_dice(self) -> None:
        trigger = "automatic critical attacks"
        routine = _routine(
            "heterogeneous hit pool",
            events=(
                AttackEvent(
                    name=trigger,
                    count=2,
                    attack_bonus=99,
                    target_ac=1,
                    crit_on_hit=True,
                ),
            ),
            hit_pool_events=(
                HitPoolDamageEvent(
                    name="d6 then d10",
                    trigger_event_names=(trigger,),
                    dice_count=2,
                    die_sides=6,
                    die_sides_sequence=(6, 10),
                    crit_doubles=True,
                ),
            ),
        )

        result = calculate_routine(routine).hit_pool_events[0]
        self.assertEqual(result.dice_count, 2)
        self.assertEqual(result.all_spent_dice, 2)
        self.assertAlmostEqual(result.expected_spent_dice, 1.9)
        self.assertAlmostEqual(result.expected_crit_dice, 1.9)
        self.assertAlmostEqual(result.all_hit_damage, 2 * (3.5 + 5.5))
        self.assertAlmostEqual(result.expected_damage, 16.91)

    def test_first_hit_rider_triggers_once_and_can_crit(self) -> None:
        trigger = "three automatic critical attacks"
        routine = _routine(
            "first-hit critical rider",
            events=(
                AttackEvent(
                    name=trigger,
                    count=3,
                    attack_bonus=99,
                    target_ac=1,
                    crit_on_hit=True,
                ),
            ),
            first_hit_rider_events=(
                FirstHitRiderEvent(
                    name="once-only 2d6 rider",
                    trigger_event_names=(trigger,),
                    damage=(DamageDice(2, 6),),
                ),
            ),
        )

        result = calculate_routine(routine).first_hit_rider_events[0]
        expected_trigger = 1 - 0.05**3
        self.assertAlmostEqual(result.trigger_chance, expected_trigger)
        self.assertAlmostEqual(result.first_hit_crit_chance, expected_trigger)
        self.assertAlmostEqual(result.all_triggered_damage, 14.0)
        self.assertAlmostEqual(result.expected_damage, expected_trigger * 14.0)

    def test_first_hit_advantage_sequence_applies_condition_only_after_a_hit(self) -> None:
        event = FirstHitAdvantageSequenceEvent(
            name="three attacks with a first-hit condition",
            count=3,
            attack_bonus=5,
            target_ac=15,
            damage=(DamageDice(1, 8),),
            flat_damage=3,
            first_hit_rider_name="2d8 rider and persistent later-attack Advantage",
            first_hit_rider_damage=(DamageDice(2, 8),),
        )
        routine = _routine(
            "persistent first-hit condition",
            first_hit_advantage_events=(event,),
        )

        result = calculate_routine(routine).first_hit_advantage_events[0]
        self.assertAlmostEqual(result.normal_hit_chance, 0.55)
        self.assertAlmostEqual(result.advantage_hit_chance, 0.7975)
        self.assertAlmostEqual(result.condition_trigger_chance, 1 - 0.45**3)
        self.assertAlmostEqual(result.first_hit_critical_trigger_chance, 0.05 * (1 + 0.45 + 0.45**2))
        self.assertAlmostEqual(result.first_hit_rider_expected_damage, 8.9235)
        self.assertAlmostEqual(result.all_hit_damage, 31.5)
        self.assertAlmostEqual(result.expected_damage, 24.762825)

        one_attack = _routine(
            "one attack cannot benefit from its own condition",
            first_hit_advantage_events=(
                FirstHitAdvantageSequenceEvent(
                    name="one attack",
                    count=1,
                    attack_bonus=5,
                    target_ac=15,
                    damage=(DamageDice(1, 8),),
                    flat_damage=3,
                    first_hit_rider_name="2d8 rider",
                    first_hit_rider_damage=(DamageDice(2, 8),),
                ),
            ),
        )
        self.assertAlmostEqual(
            calculate_routine(one_attack).first_hit_advantage_events[0].expected_damage,
            9.75,
        )

    def test_first_hit_advantage_sequence_requires_attacks_and_named_rider(self) -> None:
        routine = _routine(
            "invalid persistent condition sequence",
            first_hit_advantage_events=(
                FirstHitAdvantageSequenceEvent(
                    name="invalid sequence",
                    count=0,
                    attack_bonus=5,
                    target_ac=15,
                ),
            ),
        )
        errors = _audit_errors(routine)
        self.assertTrue(any("has no attacks" in message for message in errors))
        self.assertTrue(any("blank rider name" in message for message in errors))

    def test_extra_action_source_restricts_the_extra_action_type(self) -> None:
        invalid_round = ActionRound(
            phase="combat",
            round_number=1,
            actions=("Attack", "Cast a spell"),
            action_types=("attack", "magic"),
            extra_action_sources=("Restricted surge",),
            extra_action_allowed_types=(("attack",),),
        )
        valid_round = ActionRound(
            phase="combat",
            round_number=1,
            actions=("Attack", "Attack again"),
            action_types=("attack", "attack"),
            extra_action_sources=("Restricted surge",),
            extra_action_allowed_types=(("attack",),),
        )

        invalid = _routine("invalid extra action", execution=_execution(rounds=(invalid_round,)))
        valid = _routine("valid extra action", execution=_execution(rounds=(valid_round,)))

        self.assertTrue(any("does not allow" in message for message in _audit_errors(invalid)))
        self.assertFalse(any("does not allow" in message for message in _audit_errors(valid)))

    def test_two_slotted_spells_in_the_same_turn_are_rejected(self) -> None:
        resources = (
            ResourceUse(
                name="Action spell",
                available=1,
                recovery="long_rest",
                kind="spell_slot",
                phase="combat",
                round_number=1,
                pool="action spell slot",
            ),
            ResourceUse(
                name="Bonus-action spell",
                available=1,
                recovery="long_rest",
                kind="spell_slot",
                phase="combat",
                round_number=1,
                pool="bonus-action spell slot",
            ),
        )
        round_plan = ActionRound(
            phase="combat",
            round_number=1,
            actions=("Cast action spell",),
            action_types=("magic",),
            bonus_actions=("Cast bonus-action spell",),
        )
        routine = _routine(
            "two slotted spells",
            execution=_execution(rounds=(round_plan,), resource_uses=resources),
        )

        self.assertTrue(any("spends 2 spell slots" in message for message in _audit_errors(routine)))

    def test_shared_resource_pool_overspend_is_rejected(self) -> None:
        resources = (
            ResourceUse(
                name="First use",
                available=1,
                recovery="long_rest",
                kind="feature",
                phase="combat",
                round_number=1,
                pool="shared pool",
            ),
            ResourceUse(
                name="Second use",
                available=1,
                recovery="long_rest",
                kind="feature",
                phase="combat",
                round_number=2,
                pool="shared pool",
            ),
        )
        routine = _routine(
            "shared pool overspend",
            execution=_execution(damage_rounds=2, resource_uses=resources),
        )

        self.assertTrue(
            any("resource pool 'shared pool' spends 2 of 1" in message for message in _audit_errors(routine))
        )

    def test_resource_spend_must_point_to_an_itemized_action_round(self) -> None:
        resource = ResourceUse(
            name="unitemized setup",
            available=1,
            recovery="long_rest",
            timing="setup",
            phase="combat",
            round_number=2,
        )
        routine = _routine(
            "unitemized resource turn",
            execution=_execution(resource_uses=(resource,)),
        )

        self.assertTrue(any("without a matching action-ledger row" in message for message in _audit_errors(routine)))

    def test_round_damage_and_cold_start_use_the_full_modeled_horizon(self) -> None:
        routine = _routine(
            "two-round cold start",
            direct_events=(
                DirectDamageEvent("round-one damage", 1, flat_damage=10, round_number=1),
                DirectDamageEvent("round-two damage", 1, flat_damage=30, round_number=2),
            ),
            execution=_execution(damage_rounds=2, combat_setup_rounds=1),
        )

        result = calculate_routine(routine)
        self.assertEqual([round_result.expected_damage for round_result in result.rounds], [10.0, 30.0])
        self.assertAlmostEqual(result.expected_damage, 40.0)
        self.assertAlmostEqual(result.steady_state_dpr, 30.0)
        self.assertAlmostEqual(result.setup_amortized_dpr, 20.0)
        self.assertAlmostEqual(result.cold_start_dpr, 20.0)
        self.assertAlmostEqual(result.scored_dpr, 20.0)

    def test_prebuffed_routine_does_not_infer_a_cold_start_value(self) -> None:
        rounds = (
            ActionRound(
                phase="precombat",
                round_number=-1,
                actions=("Apply buff",),
                action_types=("magic",),
            ),
            ActionRound(
                phase="combat",
                round_number=1,
                actions=("Attack with active buff",),
                action_types=("attack",),
            ),
        )
        routine = _routine(
            "prebuffed peak",
            direct_events=(DirectDamageEvent("peak", 1, flat_damage=20),),
            burst_window="prebuffed",
            execution=_execution(rounds=rounds, precombat_setup_rounds=1),
        )

        result = calculate_routine(routine)
        self.assertIsNone(result.cold_start_dpr)
        self.assertAlmostEqual(result.steady_state_dpr, 20.0)
        self.assertAlmostEqual(result.scored_dpr, 20.0)

    def test_cold_start_rejects_precombat_setup(self) -> None:
        rounds = (
            ActionRound(
                phase="precombat",
                round_number=-1,
                actions=("Apply buff",),
                action_types=("magic",),
            ),
            ActionRound(
                phase="combat",
                round_number=1,
                actions=("Attack",),
                action_types=("attack",),
            ),
        )
        routine = _routine(
            "false cold start",
            execution=_execution(rounds=rounds, precombat_setup_rounds=1),
        )

        self.assertTrue(any("cold_start" in message for message in _audit_errors(routine)))

    def test_triggered_damage_must_share_the_triggering_attack_round(self) -> None:
        routine = _routine(
            "cross-round first-hit rider",
            events=(AttackEvent("round-one attack", 1, 5, round_number=1),),
            first_hit_rider_events=(
                FirstHitRiderEvent(
                    "misplaced rider",
                    trigger_event_names=("round-one attack",),
                    damage=(DamageDice(1, 6),),
                    round_number=2,
                ),
            ),
            execution=_execution(damage_rounds=2),
        )

        self.assertTrue(any("but trigger" in message for message in _audit_errors(routine)))

    def test_vex_sequence_cannot_change_attack_count_based_on_carried_state(self) -> None:
        routine = _routine(
            "invalid adaptive Vex count",
            vex_sequence_events=(
                VexSequenceEvent(
                    name="invalid Vex order",
                    attack_bonus=5,
                    target_ac=13,
                    rounds=(
                        VexSequenceRound(
                            1,
                            sequence_without_vex=("vex",),
                            sequence_with_vex=("vex", "other"),
                        ),
                    ),
                ),
            ),
        )

        self.assertTrue(any("changes attack count by state" in message for message in _audit_errors(routine)))

        unknown_kind = _routine(
            "invalid Vex kind",
            vex_sequence_events=(
                VexSequenceEvent(
                    name="unknown attack kind",
                    attack_bonus=5,
                    target_ac=13,
                    rounds=(VexSequenceRound(1, ("nick",)),),  # type: ignore[arg-type]
                ),
            ),
        )
        self.assertTrue(any("unknown attack kinds" in message for message in _audit_errors(unknown_kind)))

    def test_heterogeneous_vex_sequence_audit_rejects_ambiguous_profiles_and_empty_rider(self) -> None:
        routine = _routine(
            "invalid heterogeneous Vex profiles",
            vex_sequence_events=(
                VexSequenceEvent(
                    name="ambiguous profiles",
                    attack_bonus=5,
                    target_ac=13,
                    damage=(DamageDice(1, 6),),
                    attack_profiles=(
                        VexAttackProfile("blade", "vex", (DamageDice(1, 6),)),
                        VexAttackProfile("blade", "other", (DamageDice(1, 8),)),
                    ),
                    first_hit_rider=VexFirstHitRider("empty rider"),
                    rounds=(VexSequenceRound(1, ("blade",)),),
                ),
            ),
        )

        errors = _audit_errors(routine)
        self.assertTrue(any("duplicate attack profile" in message for message in errors))
        self.assertTrue(any("mixes heterogeneous attack profiles" in message for message in errors))
        self.assertTrue(any("has no damage" in message for message in errors))

    def test_vex_sequence_audit_requires_increasing_rounds_and_the_same_attack_multiset(self) -> None:
        descending = _routine(
            "descending Vex rounds",
            vex_sequence_events=(
                VexSequenceEvent(
                    name="descending order",
                    attack_bonus=5,
                    target_ac=13,
                    rounds=(
                        VexSequenceRound(2, ("vex",)),
                        VexSequenceRound(1, ("vex",)),
                    ),
                ),
            ),
            execution=_execution(damage_rounds=2),
        )
        changed_multiset = _routine(
            "changed Vex multiset",
            vex_sequence_events=(
                VexSequenceEvent(
                    name="changed attack types",
                    attack_bonus=5,
                    target_ac=13,
                    rounds=(
                        VexSequenceRound(
                            1,
                            sequence_without_vex=("vex", "vex"),
                            sequence_with_vex=("vex", "other"),
                        ),
                    ),
                ),
            ),
        )
        legal_gap = _routine(
            "legal gapped Vex rounds",
            vex_sequence_events=(
                VexSequenceEvent(
                    name="round 1 then round 3",
                    attack_bonus=5,
                    target_ac=13,
                    rounds=(
                        VexSequenceRound(1, ("vex",)),
                        VexSequenceRound(3, ("other",)),
                    ),
                ),
            ),
            execution=_execution(damage_rounds=3),
        )

        self.assertTrue(any("strictly increasing" in message for message in _audit_errors(descending)))
        self.assertTrue(any("multiset" in message for message in _audit_errors(changed_multiset)))
        self.assertEqual(_audit_errors(legal_gap), ())

    def test_target_ac_and_save_bonus_must_match_the_level_category_reference(self) -> None:
        routine = _routine(
            "drifted target assumptions",
            events=(AttackEvent("attack", 1, 5, target_ac=14),),
            save_events=(
                SaveEvent(
                    "save",
                    1,
                    save_dc=13,
                    save_bonus=0,
                    save_ability="dex",
                ),
            ),
        )

        errors = _audit_errors(routine)
        self.assertTrue(any("reference AC is 13" in message for message in errors))
        self.assertTrue(any("dex +0" in message and "reference is +2" in message for message in errors))

    def test_miss_advantage_sequence_refreshes_after_each_final_miss(self) -> None:
        attack = AttackEvent(
            "three ordered attacks",
            3,
            5,
            (DamageDice(1, 8),),
            target_ac=13,
        )
        routine = _routine(
            "miss grants next Advantage",
            events=(attack,),
            miss_advantage_sequence_events=(
                MissAdvantageSequenceEvent(
                    "same-target miss sequence",
                    (attack.name,),
                ),
            ),
        )

        result = calculate_routine(routine)
        sequence = result.miss_advantage_sequence_events[0]
        normal_hit, advantage_hit = 0.65, 0.8775
        normal_crit, advantage_crit = 0.05, 0.0975
        state_after_first = 1 - normal_hit
        state_after_second = (
            state_after_first * (1 - advantage_hit)
            + (1 - state_after_first) * (1 - normal_hit)
        )
        expected_hits = (
            normal_hit
            + state_after_first * advantage_hit
            + (1 - state_after_first) * normal_hit
            + state_after_second * advantage_hit
            + (1 - state_after_second) * normal_hit
        )
        expected_crits = (
            normal_crit
            + state_after_first * advantage_crit
            + (1 - state_after_first) * normal_crit
            + state_after_second * advantage_crit
            + (1 - state_after_second) * normal_crit
        )

        self.assertAlmostEqual(sequence.expected_empowered_attacks, 0.620375)
        self.assertAlmostEqual(sequence.rounds[0].start_advantage_chance, 0.0)
        self.assertAlmostEqual(
            sequence.rounds[0].end_advantage_chance,
            state_after_second * (1 - advantage_hit)
            + (1 - state_after_second) * (1 - normal_hit),
        )
        self.assertAlmostEqual(result.expected_damage, (expected_hits + expected_crits) * 4.5)

    def test_studied_attacks_is_applied_only_to_fighter_13_plus_rows(self) -> None:
        routines = all_routines()
        sustained = routines["fighter-17-longbow-sustained"]
        surge = routines["fighter-17-longbow-action-surge-cold-start"]
        item = routines["fighter-20-vorpal-polearm-cme4"]
        paralyzed = routines["fighter-20-vorpal-polearm-cme4-paralyzed"]
        fighter_dip = routines[
            "valor-bard16-warlock2-fighter2-cme-turret-longbow-battle-magic"
        ]

        self.assertEqual(len(sustained.miss_advantage_sequence_events), 1)
        self.assertEqual(len(surge.miss_advantage_sequence_events), 1)
        self.assertEqual(len(item.miss_advantage_sequence_events), 1)
        self.assertEqual(len(fighter_dip.miss_advantage_sequence_events), 0)
        self.assertAlmostEqual(calculate_routine(sustained).scored_dpr, 35.08771875)
        self.assertAlmostEqual(calculate_routine(surge).scored_dpr, 63.7405571673597)
        self.assertAlmostEqual(calculate_routine(item).scored_dpr, 212.1574995793746)
        self.assertAlmostEqual(calculate_routine(paralyzed).scored_dpr, 371.14725)

    def test_studied_attacks_carries_to_the_adjacent_round_and_expires_across_a_gap(self) -> None:
        round_one = AttackEvent("round one", 1, 5, target_ac=13, round_number=1)
        round_two = AttackEvent("round two", 1, 5, target_ac=13, round_number=2)
        adjacent = _routine(
            "adjacent Studied Attacks rounds",
            events=(round_one, round_two),
            miss_advantage_sequence_events=(
                MissAdvantageSequenceEvent("adjacent sequence", (round_one.name, round_two.name)),
            ),
            execution=_execution(damage_rounds=2),
        )
        round_three = AttackEvent("round three", 1, 5, target_ac=13, round_number=3)
        gapped = _routine(
            "gapped Studied Attacks rounds",
            events=(round_one, round_three),
            miss_advantage_sequence_events=(
                MissAdvantageSequenceEvent("gapped sequence", (round_one.name, round_three.name)),
            ),
            execution=_execution(damage_rounds=3),
        )

        adjacent_rounds = calculate_routine(adjacent).miss_advantage_sequence_events[0].rounds
        gapped_rounds = calculate_routine(gapped).miss_advantage_sequence_events[0].rounds
        self.assertAlmostEqual(adjacent_rounds[1].start_advantage_chance, 0.35)
        self.assertAlmostEqual(gapped_rounds[1].start_advantage_chance, 0.0)

    def test_all_existing_benchmarks_have_no_execution_audit_errors(self) -> None:
        failures = {
            routine_id: _audit_errors(routine)
            for routine_id, routine in all_routines().items()
            if _audit_errors(routine)
        }
        self.assertEqual(failures, {})

    def test_item_and_condition_ceilings_do_not_receive_ex_automatically(self) -> None:
        routines = {
            variant: _routine(
                f"{variant} pressure",
                direct_events=(DirectDamageEvent("extreme damage", 1, flat_damage=1000),),
                variant=variant,
            )
            for variant in ("item_ceiling", "condition_ceiling")
        }

        rows = build_calibration_rows(routines)
        self.assertEqual({row.variant for row in rows}, {"item_ceiling", "condition_ceiling"})
        for row in rows:
            with self.subTest(variant=row.variant):
                self.assertEqual(row.threshold_rank, "EX")
                self.assertTrue(row.ex_candidate)
                self.assertFalse(row.ex_verified)
                self.assertEqual(row.default_calibrated_rank, "-")
                self.assertEqual(row.ceiling_rank, "S+")

    def test_break_risk_realization_requires_impact_and_ordered_rank_stays_capped(self) -> None:
        pressure_event = (DirectDamageEvent("extreme damage", 1, flat_damage=1000),)
        unverified = _routine("unverified EX pressure", direct_events=pressure_event)
        missing_impact = _routine(
            "missing break-risk impact",
            direct_events=pressure_event,
            ex_realized=True,
        )
        verified = _routine(
            "verified break-risk route",
            direct_events=pressure_event,
            ex_realized=True,
            ex_impact="This legal same-tier routine removes the reference encounter before it can act.",
        )

        unverified_row = build_calibration_rows({"unverified": unverified})[0]
        verified_row = build_calibration_rows({"verified": verified})[0]
        self.assertEqual(unverified_row.threshold_rank, "EX")
        self.assertEqual(unverified_row.default_calibrated_rank, "S+")
        self.assertEqual(verified_row.default_calibrated_rank, "S+")
        self.assertTrue(any("realized-impact" in message for message in _audit_errors(missing_impact)))
        with self.assertRaisesRegex(ValueError, "realized-impact"):
            build_calibration_rows({"missing-impact": missing_impact})


if __name__ == "__main__":
    unittest.main()
