from __future__ import annotations

from dataclasses import dataclass, replace
from math import ceil, floor

from .model import (
    AttackEvent,
    ConditionalDamageEvent,
    DamageRoutine,
    DirectDamageEvent,
    FirstHitAdvantageSequenceEvent,
    FirstHitRiderEvent,
    HitPoolDamageEvent,
    MissAdvantageSequenceEvent,
    MissRerollEvent,
    SaveEvent,
    VexChainEvent,
    VexSequenceEvent,
)


@dataclass(frozen=True)
class EventResult:
    name: str
    count: int
    hit_chance: float
    miss_chance: float
    crit_chance: float
    natural_20_chance: float
    crit_min: int
    crit_on_hit: bool
    miss_damage: float
    all_hit_damage: float
    expected_damage: float
    round_number: int


@dataclass(frozen=True)
class VexChainResult:
    name: str
    count: int
    normal_hit_chance: float
    advantage_hit_chance: float
    normal_crit_chance: float
    advantage_crit_chance: float
    normal_natural_20_chance: float
    advantage_natural_20_chance: float
    crit_min: int
    crit_on_hit: bool
    all_hit_damage: float
    expected_damage: float
    round_number: int


@dataclass(frozen=True)
class VexSequenceRoundResult:
    round_number: int
    count: int
    sequence_without_vex: tuple[str, ...]
    sequence_with_vex: tuple[str, ...]
    start_vex_chance: float
    end_vex_chance: float
    first_hit_rider_expected_triggers: float
    first_hit_rider_expected_critical_triggers: float
    first_hit_rider_all_hit_damage: float
    first_hit_rider_expected_damage: float
    all_hit_damage: float
    expected_damage: float


@dataclass(frozen=True)
class VexSequenceResult:
    name: str
    count: int
    normal_hit_chance: float
    advantage_hit_chance: float
    normal_crit_chance: float
    advantage_crit_chance: float
    first_hit_rider_name: str | None
    first_hit_rider_expected_triggers: float
    first_hit_rider_expected_critical_triggers: float
    first_hit_rider_all_hit_damage: float
    first_hit_rider_expected_damage: float
    all_hit_damage: float
    expected_damage: float
    rounds: tuple[VexSequenceRoundResult, ...]


@dataclass(frozen=True)
class SaveEventResult:
    name: str
    count: int
    target_count: int
    save_ability: str | None
    fail_chance: float
    all_failed_damage: float
    expected_damage: float
    round_number: int


@dataclass(frozen=True)
class DirectEventResult:
    name: str
    count: int
    target_count: int
    damage: float
    round_number: int


@dataclass(frozen=True)
class ConditionalEventResult:
    name: str
    trigger_chance: float
    target_count: int
    all_triggered_damage: float
    expected_damage: float
    round_number: int


@dataclass(frozen=True)
class FirstHitRiderResult:
    name: str
    trigger_chance: float
    first_hit_crit_chance: float
    target_count: int
    all_triggered_damage: float
    expected_damage: float
    round_number: int


@dataclass(frozen=True)
class FirstHitAdvantageSequenceResult:
    name: str
    count: int
    normal_hit_chance: float
    advantage_hit_chance: float
    normal_crit_chance: float
    advantage_crit_chance: float
    condition_trigger_chance: float
    first_hit_critical_trigger_chance: float
    first_hit_rider_name: str
    first_hit_rider_all_hit_damage: float
    first_hit_rider_expected_damage: float
    all_hit_damage: float
    expected_damage: float
    round_number: int


@dataclass(frozen=True)
class MissAdvantageSequenceRoundResult:
    round_number: int
    count: int
    start_advantage_chance: float
    end_advantage_chance: float
    expected_empowered_attacks: float
    all_hit_damage: float
    expected_damage: float


@dataclass(frozen=True)
class MissAdvantageSequenceResult:
    name: str
    count: int
    initial_advantage: bool
    expected_empowered_attacks: float
    reroll_increment: float
    all_hit_damage: float
    expected_damage: float
    rounds: tuple[MissAdvantageSequenceRoundResult, ...]


@dataclass(frozen=True)
class HitPoolEventResult:
    name: str
    dice_count: int
    expected_spent_dice: float
    expected_crit_dice: float
    all_spent_dice: int
    all_hit_damage: float
    expected_damage: float
    round_number: int


@dataclass(frozen=True)
class MissRerollEventResult:
    name: str
    uses: int
    trigger_chance: float
    all_hit_damage: float
    expected_damage: float
    round_number: int


@dataclass(frozen=True)
class RoundDamageResult:
    round_number: int
    all_hit_damage: float
    expected_damage: float


@dataclass(frozen=True)
class RoutineResult:
    name: str
    all_hit_damage: float
    expected_damage: float
    steady_state_dpr: float
    setup_amortized_dpr: float
    cold_start_dpr: float | None
    scored_dpr: float
    rounds: tuple[RoundDamageResult, ...]
    range_band: str
    burst_window: str
    recovery: str
    setup: str
    resources: tuple[str, ...]
    events: tuple[EventResult, ...]
    vex_events: tuple[VexChainResult, ...]
    vex_sequence_events: tuple[VexSequenceResult, ...]
    save_events: tuple[SaveEventResult, ...]
    direct_events: tuple[DirectEventResult, ...]
    conditional_events: tuple[ConditionalEventResult, ...]
    first_hit_rider_events: tuple[FirstHitRiderResult, ...]
    first_hit_advantage_events: tuple[FirstHitAdvantageSequenceResult, ...]
    miss_advantage_sequence_events: tuple[MissAdvantageSequenceResult, ...]
    hit_pool_events: tuple[HitPoolEventResult, ...]
    miss_reroll_events: tuple[MissRerollEventResult, ...]
    notes: tuple[str, ...]


def _is_hit_and_crit(
    roll: int,
    attack_bonus: int,
    target_ac: float,
    crit_min: int,
    crit_on_hit: bool = False,
) -> tuple[bool, bool]:
    if roll == 20:
        return True, True
    if roll == 1:
        return False, False
    hit = roll + attack_bonus >= target_ac
    return hit, hit and (crit_on_hit or roll >= crit_min)


def _single_roll_probs(
    attack_bonus: int,
    target_ac: float,
    crit_min: int = 20,
    crit_on_hit: bool = False,
) -> tuple[float, float]:
    if floor(target_ac) != ceil(target_ac):
        lower = _single_roll_probs(attack_bonus, floor(target_ac), crit_min, crit_on_hit)
        upper = _single_roll_probs(attack_bonus, ceil(target_ac), crit_min, crit_on_hit)
        upper_weight = target_ac - floor(target_ac)
        return tuple(
            low * (1 - upper_weight) + high * upper_weight
            for low, high in zip(lower, upper, strict=True)
        )
    hits = 0
    crits = 0
    for roll in range(1, 21):
        hit, crit = _is_hit_and_crit(roll, attack_bonus, target_ac, crit_min, crit_on_hit)
        if hit:
            hits += 1
        if crit:
            crits += 1
    return hits / 20, crits / 20


def _advantage_probs(
    attack_bonus: int,
    target_ac: float,
    crit_min: int = 20,
    crit_on_hit: bool = False,
) -> tuple[float, float]:
    if floor(target_ac) != ceil(target_ac):
        lower = _advantage_probs(attack_bonus, floor(target_ac), crit_min, crit_on_hit)
        upper = _advantage_probs(attack_bonus, ceil(target_ac), crit_min, crit_on_hit)
        upper_weight = target_ac - floor(target_ac)
        return tuple(
            low * (1 - upper_weight) + high * upper_weight
            for low, high in zip(lower, upper, strict=True)
        )
    hits = 0
    crits = 0
    total = 20 * 20
    for a in range(1, 21):
        for b in range(1, 21):
            roll = max(a, b)
            hit, crit = _is_hit_and_crit(roll, attack_bonus, target_ac, crit_min, crit_on_hit)
            if hit:
                hits += 1
            if crit:
                crits += 1
    return hits / total, crits / total


def _disadvantage_probs(
    attack_bonus: int,
    target_ac: float,
    crit_min: int = 20,
    crit_on_hit: bool = False,
) -> tuple[float, float]:
    if floor(target_ac) != ceil(target_ac):
        lower = _disadvantage_probs(attack_bonus, floor(target_ac), crit_min, crit_on_hit)
        upper = _disadvantage_probs(attack_bonus, ceil(target_ac), crit_min, crit_on_hit)
        upper_weight = target_ac - floor(target_ac)
        return tuple(
            low * (1 - upper_weight) + high * upper_weight
            for low, high in zip(lower, upper, strict=True)
        )
    hits = 0
    crits = 0
    total = 20 * 20
    for a in range(1, 21):
        for b in range(1, 21):
            roll = min(a, b)
            hit, crit = _is_hit_and_crit(roll, attack_bonus, target_ac, crit_min, crit_on_hit)
            if hit:
                hits += 1
            if crit:
                crits += 1
    return hits / total, crits / total


def hit_and_crit_chance(event: AttackEvent) -> tuple[float, float]:
    if event.advantage == "advantage":
        return _advantage_probs(event.attack_bonus, event.target_ac, event.crit_min, event.crit_on_hit)
    if event.advantage == "disadvantage":
        return _disadvantage_probs(event.attack_bonus, event.target_ac, event.crit_min, event.crit_on_hit)
    return _single_roll_probs(event.attack_bonus, event.target_ac, event.crit_min, event.crit_on_hit)


def natural_20_chance(advantage: str) -> float:
    if advantage == "advantage":
        return 1 - (19 / 20) ** 2
    if advantage == "disadvantage":
        return (1 / 20) ** 2
    return 1 / 20


def calculate_event(event: AttackEvent) -> EventResult:
    hit_chance, crit_chance = hit_and_crit_chance(event)
    nat20_chance = natural_20_chance(event.advantage)
    miss_chance = 1 - hit_chance
    dice_average = sum(d.average for d in event.damage)
    crit_extra = sum(d.average for d in event.damage if d.crit_doubles)
    normal_hit_damage = dice_average + event.flat_damage
    expected_per_attack = (
        hit_chance * normal_hit_damage
        + crit_chance * (crit_extra + event.crit_flat_damage)
        + nat20_chance * event.natural_20_flat_damage
        + miss_chance * event.miss_damage
    )
    all_hit_per_attack = normal_hit_damage + crit_extra + event.crit_flat_damage if event.crit_on_hit else normal_hit_damage
    return EventResult(
        name=event.name,
        count=event.count,
        hit_chance=hit_chance,
        miss_chance=miss_chance,
        crit_chance=crit_chance,
        natural_20_chance=nat20_chance,
        crit_min=event.crit_min,
        crit_on_hit=event.crit_on_hit,
        miss_damage=event.miss_damage,
        all_hit_damage=event.count * all_hit_per_attack,
        expected_damage=event.count * expected_per_attack,
        round_number=event.round_number,
    )


def _combine_advantage(base: str, granted: bool) -> str:
    """Combine one granted Advantage source with an attack's base state."""

    if not granted or base == "advantage":
        return base
    if base == "disadvantage":
        return "normal"
    return "advantage"


def _roll_states(advantage: str) -> tuple[tuple[int, ...], ...]:
    if advantage == "normal":
        return tuple((roll,) for roll in range(1, 21))
    return tuple((a, b) for a in range(1, 21) for b in range(1, 21))


def _selected_roll(state: tuple[int, ...], advantage: str) -> int:
    if advantage == "advantage":
        return max(state)
    if advantage == "disadvantage":
        return min(state)
    return state[0]


def _attack_outcome_distribution_at_ac(
    event: AttackEvent,
    advantage: str,
    reroll_mode: str | None,
) -> dict[tuple[bool, bool, bool, float, bool], float]:
    """Enumerate final attack outcomes, optionally rerolling the first miss.

    The final boolean records whether the optional reroll was consumed.  A
    ``one_d20`` reroll retains the higher original die before recomputing an
    Advantage or Disadvantage roll, matching the existing 2024 reroll model.
    """

    initial_states = _roll_states(advantage)
    initial_weight = 1 / len(initial_states)
    outcomes: dict[tuple[bool, bool, bool, float, bool], float] = {}

    def add(selected: int, probability: float, rerolled: bool) -> None:
        hit, crit = _is_hit_and_crit(
            selected,
            event.attack_bonus,
            event.target_ac,
            event.crit_min,
            event.crit_on_hit,
        )
        key = (
            hit,
            crit,
            selected == 20,
            _damage_for_selected_roll(event, selected),
            rerolled,
        )
        outcomes[key] = outcomes.get(key, 0.0) + probability

    for state in initial_states:
        selected = _selected_roll(state, advantage)
        hit, _ = _is_hit_and_crit(
            selected,
            event.attack_bonus,
            event.target_ac,
            event.crit_min,
            event.crit_on_hit,
        )
        if hit or reroll_mode is None:
            add(selected, initial_weight, False)
            continue

        if reroll_mode == "one_d20":
            retained = None if len(state) == 1 else max(state)
            for reroll in range(1, 21):
                if advantage == "advantage":
                    final_roll = max(retained, reroll)
                elif advantage == "disadvantage":
                    final_roll = min(retained, reroll)
                else:
                    final_roll = reroll
                add(final_roll, initial_weight / 20, True)
            continue

        if reroll_mode == "attack_roll":
            reroll_states = _roll_states(advantage)
            reroll_weight = initial_weight / len(reroll_states)
            for reroll_state in reroll_states:
                add(_selected_roll(reroll_state, advantage), reroll_weight, True)
            continue

        raise ValueError(f"unknown reroll mode {reroll_mode!r}")
    return outcomes


def _attack_outcome_distribution(
    event: AttackEvent,
    advantage: str,
    reroll_mode: str | None = None,
) -> dict[tuple[bool, bool, bool, float, bool], float]:
    """Return final outcomes, interpolating fractional reference ACs."""

    if floor(event.target_ac) == ceil(event.target_ac):
        return _attack_outcome_distribution_at_ac(event, advantage, reroll_mode)

    lower_ac = floor(event.target_ac)
    upper_ac = ceil(event.target_ac)
    upper_weight = event.target_ac - lower_ac
    outcomes: dict[tuple[bool, bool, bool, float, bool], float] = {}
    for target_ac, weight in (
        (lower_ac, 1 - upper_weight),
        (upper_ac, upper_weight),
    ):
        branch = _attack_outcome_distribution_at_ac(
            replace(event, target_ac=target_ac),
            advantage,
            reroll_mode,
        )
        for outcome, probability in branch.items():
            outcomes[outcome] = outcomes.get(outcome, 0.0) + probability * weight
    return outcomes


@dataclass(frozen=True)
class _MissAdvantageSimulation:
    event_results: tuple[EventResult, ...]
    round_results: tuple[MissAdvantageSequenceRoundResult, ...]
    hit_pool_expected_spent_dice: float
    hit_pool_expected_crit_dice: float
    hit_pool_expected_damage: float
    reroll_trigger_chance: float
    expected_empowered_attacks: float
    all_hit_damage: float
    expected_damage: float


def _simulate_miss_advantage_sequence(
    sequence: MissAdvantageSequenceEvent,
    attack_events_by_name: dict[str, AttackEvent],
    *,
    hit_pool_event: HitPoolDamageEvent | None = None,
    miss_reroll_event: MissRerollEvent | None = None,
) -> _MissAdvantageSimulation:
    """Resolve an ordered same-target miss-to-next-Advantage state machine."""

    ordered_events: list[AttackEvent] = []
    for name in sequence.trigger_event_names:
        try:
            ordered_events.append(attack_events_by_name[name])
        except KeyError as error:
            raise ValueError(
                f"miss-Advantage sequence {sequence.name!r} references missing attack {name!r}"
            ) from error
    if not ordered_events:
        raise ValueError(f"miss-Advantage sequence {sequence.name!r} has no attacks")

    hit_pool_names = set(hit_pool_event.trigger_event_names) if hit_pool_event else set()
    reroll_names = (
        set(miss_reroll_event.trigger_event_names) if miss_reroll_event else set()
    )
    die_sides_sequence: tuple[int, ...] = ()
    if hit_pool_event is not None:
        die_sides_sequence = hit_pool_event.die_sides_sequence or (
            hit_pool_event.die_sides,
        ) * hit_pool_event.dice_count

    # State is (carried miss-Advantage, hit-pool dice spent, reroll consumed).
    state_distribution: dict[tuple[bool, int, bool], float] = {
        (sequence.initial_advantage, 0, False): 1.0
    }
    event_accumulators = {
        event.name: {
            "hit": 0.0,
            "miss": 0.0,
            "crit": 0.0,
            "nat20": 0.0,
            "expected": 0.0,
        }
        for event in ordered_events
    }
    expected_spent_dice = 0.0
    expected_crit_dice = 0.0
    expected_hit_pool_damage = 0.0
    expected_empowered_attacks = 0.0
    round_results: list[MissAdvantageSequenceRoundResult] = []
    total_expected = 0.0
    total_all_hit = 0.0
    total_count = 0
    previous_round: int | None = None

    round_numbers: list[int] = []
    events_by_round: dict[int, list[AttackEvent]] = {}
    for event in ordered_events:
        if event.round_number not in events_by_round:
            round_numbers.append(event.round_number)
            events_by_round[event.round_number] = []
        events_by_round[event.round_number].append(event)

    for round_number in round_numbers:
        if previous_round is not None and round_number <= previous_round:
            raise ValueError(
                f"miss-Advantage sequence {sequence.name!r} round numbers must be increasing"
            )
        if previous_round is not None and round_number > previous_round + 1:
            reset_distribution: dict[tuple[bool, int, bool], float] = {}
            for (_, pool_used, reroll_used), chance in state_distribution.items():
                key = (False, pool_used, reroll_used)
                reset_distribution[key] = reset_distribution.get(key, 0.0) + chance
            state_distribution = reset_distribution

        start_advantage_chance = sum(
            chance
            for (has_advantage, _, _), chance in state_distribution.items()
            if has_advantage
        )
        round_expected = 0.0
        round_empowered_attacks = 0.0
        round_count = 0
        round_all_hit = 0.0

        for event in events_by_round[round_number]:
            ordinary_all_hit = calculate_event(event).all_hit_damage
            round_all_hit += ordinary_all_hit
            total_all_hit += ordinary_all_hit
            for _ in range(event.count):
                next_distribution: dict[tuple[bool, int, bool], float] = {}
                for (has_advantage, pool_used, reroll_used), state_chance in state_distribution.items():
                    if not state_chance:
                        continue
                    effective_advantage = _combine_advantage(
                        event.advantage,
                        has_advantage,
                    )
                    if has_advantage and event.advantage != "advantage":
                        expected_empowered_attacks += state_chance
                        round_empowered_attacks += state_chance
                    reroll_mode = None
                    if (
                        miss_reroll_event is not None
                        and not reroll_used
                        and event.name in reroll_names
                        and event.round_number == miss_reroll_event.round_number
                    ):
                        reroll_mode = miss_reroll_event.reroll_mode
                    outcomes = _attack_outcome_distribution(
                        event,
                        effective_advantage,
                        reroll_mode,
                    )
                    for (
                        hit,
                        crit,
                        natural_20,
                        attack_damage,
                        rerolled,
                    ), outcome_chance in outcomes.items():
                        chance = state_chance * outcome_chance
                        accumulator = event_accumulators[event.name]
                        accumulator["hit" if hit else "miss"] += chance
                        if crit:
                            accumulator["crit"] += chance
                        if natural_20:
                            accumulator["nat20"] += chance
                        accumulator["expected"] += chance * attack_damage
                        round_expected += chance * attack_damage
                        total_expected += chance * attack_damage

                        next_pool_used = pool_used
                        if (
                            hit
                            and hit_pool_event is not None
                            and event.name in hit_pool_names
                            and event.round_number == hit_pool_event.round_number
                            and pool_used < len(die_sides_sequence)
                        ):
                            die_average = (die_sides_sequence[pool_used] + 1) / 2
                            pool_damage = die_average
                            if crit and hit_pool_event.crit_doubles:
                                pool_damage += die_average
                            expected_spent_dice += chance
                            if crit:
                                expected_crit_dice += chance
                            expected_hit_pool_damage += chance * pool_damage
                            round_expected += chance * pool_damage
                            total_expected += chance * pool_damage
                            next_pool_used += 1

                        key = (
                            not hit,
                            next_pool_used,
                            reroll_used or rerolled,
                        )
                        next_distribution[key] = next_distribution.get(key, 0.0) + chance
                state_distribution = next_distribution
                round_count += 1
                total_count += 1

        end_advantage_chance = sum(
            chance
            for (has_advantage, _, _), chance in state_distribution.items()
            if has_advantage
        )
        round_results.append(
            MissAdvantageSequenceRoundResult(
                round_number=round_number,
                count=round_count,
                start_advantage_chance=start_advantage_chance,
                end_advantage_chance=end_advantage_chance,
                expected_empowered_attacks=round_empowered_attacks,
                all_hit_damage=round_all_hit,
                expected_damage=round_expected,
            )
        )
        previous_round = round_number

    event_results: list[EventResult] = []
    for event in ordered_events:
        accumulator = event_accumulators[event.name]
        ordinary = calculate_event(event)
        event_results.append(
            EventResult(
                name=event.name,
                count=event.count,
                hit_chance=accumulator["hit"] / event.count,
                miss_chance=accumulator["miss"] / event.count,
                crit_chance=accumulator["crit"] / event.count,
                natural_20_chance=accumulator["nat20"] / event.count,
                crit_min=event.crit_min,
                crit_on_hit=event.crit_on_hit,
                miss_damage=event.miss_damage,
                all_hit_damage=ordinary.all_hit_damage,
                expected_damage=accumulator["expected"],
                round_number=event.round_number,
            )
        )

    if hit_pool_event is not None:
        trigger_count = sum(
            attack_events_by_name[name].count for name in hit_pool_event.trigger_event_names
        )
        all_spent_dice = min(trigger_count, len(die_sides_sequence))
        all_hit_pool_damage = 0.0
        used = 0
        for name in hit_pool_event.trigger_event_names:
            attack = attack_events_by_name[name]
            for _ in range(attack.count):
                if used >= all_spent_dice:
                    break
                die_average = (die_sides_sequence[used] + 1) / 2
                all_hit_pool_damage += die_average
                if attack.crit_on_hit and hit_pool_event.crit_doubles:
                    all_hit_pool_damage += die_average
                used += 1
        total_all_hit += all_hit_pool_damage
        for index, result in enumerate(round_results):
            if result.round_number == hit_pool_event.round_number:
                round_results[index] = replace(
                    result,
                    all_hit_damage=result.all_hit_damage + all_hit_pool_damage,
                )
                break

    reroll_trigger_chance = sum(
        chance
        for (_, _, reroll_used), chance in state_distribution.items()
        if reroll_used
    )
    return _MissAdvantageSimulation(
        event_results=tuple(event_results),
        round_results=tuple(round_results),
        hit_pool_expected_spent_dice=expected_spent_dice,
        hit_pool_expected_crit_dice=expected_crit_dice,
        hit_pool_expected_damage=expected_hit_pool_damage,
        reroll_trigger_chance=reroll_trigger_chance,
        expected_empowered_attacks=expected_empowered_attacks,
        all_hit_damage=total_all_hit,
        expected_damage=total_expected,
    )


def _expected_per_attack(
    hit_chance: float,
    crit_chance: float,
    dice_average: float,
    crit_extra: float,
    flat_damage: float,
) -> float:
    return hit_chance * (dice_average + flat_damage) + crit_chance * crit_extra


def calculate_vex_chain_event(event: VexChainEvent) -> VexChainResult:
    normal_hit, normal_crit = _single_roll_probs(event.attack_bonus, event.target_ac, event.crit_min, event.crit_on_hit)
    advantage_hit, advantage_crit = _advantage_probs(event.attack_bonus, event.target_ac, event.crit_min, event.crit_on_hit)
    normal_nat20 = natural_20_chance("normal")
    advantage_nat20 = natural_20_chance("advantage")
    dice_average = sum(d.average for d in event.damage)
    crit_extra = sum(d.average for d in event.damage if d.crit_doubles)
    all_hit_per_attack = dice_average + event.flat_damage
    normal_expected = _expected_per_attack(normal_hit, normal_crit, dice_average, crit_extra, event.flat_damage) + normal_nat20 * event.natural_20_flat_damage
    advantage_expected = _expected_per_attack(advantage_hit, advantage_crit, dice_average, crit_extra, event.flat_damage) + advantage_nat20 * event.natural_20_flat_damage

    advantage_state = 1.0 if event.initial_advantage else 0.0
    expected_damage = 0.0
    for _ in range(event.count):
        expected_damage += advantage_state * advantage_expected + (1 - advantage_state) * normal_expected
        advantage_state = advantage_state * advantage_hit + (1 - advantage_state) * normal_hit

    return VexChainResult(
        name=event.name,
        count=event.count,
        normal_hit_chance=normal_hit,
        advantage_hit_chance=advantage_hit,
        normal_crit_chance=normal_crit,
        advantage_crit_chance=advantage_crit,
        normal_natural_20_chance=normal_nat20,
        advantage_natural_20_chance=advantage_nat20,
        crit_min=event.crit_min,
        crit_on_hit=event.crit_on_hit,
        all_hit_damage=event.count * all_hit_per_attack,
        expected_damage=expected_damage,
        round_number=event.round_number,
    )


def calculate_vex_sequence_event(event: VexSequenceEvent) -> VexSequenceResult:
    """Calculate ordered Vex attacks, including state carried between rounds.

    A current Vex state is consumed by the next attack roll whether that attack
    hits or misses. A successful attack marked ``"vex"`` then creates a fresh
    state. The declared order may depend on whether Vex survived into the
    round, which models a player's legal, observable choice without treating
    every Nick or Dual Wielder attack as though it also granted Vex.
    """

    normal_hit, normal_crit = _single_roll_probs(
        event.attack_bonus, event.target_ac, event.crit_min, event.crit_on_hit
    )
    advantage_hit, advantage_crit = _advantage_probs(
        event.attack_bonus, event.target_ac, event.crit_min, event.crit_on_hit
    )
    normal_nat20 = natural_20_chance("normal")
    advantage_nat20 = natural_20_chance("advantage")

    if event.attack_profiles:
        profiles = {profile.name: profile for profile in event.attack_profiles}
    else:
        # Keep the original homogeneous ``vex``/``other`` interface intact.
        from .model import VexAttackProfile

        profiles = {
            kind: VexAttackProfile(
                name=kind,
                kind=kind,
                damage=event.damage,
                flat_damage=event.flat_damage,
                natural_20_flat_damage=event.natural_20_flat_damage,
            )
            for kind in ("vex", "other")
        }

    def profile_math(profile_name: str, has_vex: bool) -> tuple[float, float, float, float]:
        try:
            profile = profiles[profile_name]
        except KeyError as error:
            raise ValueError(
                f"Vex sequence {event.name!r} has unknown attack kind/profile {profile_name!r}"
            ) from error
        dice_average = sum(d.average for d in profile.damage)
        crit_extra = sum(d.average for d in profile.damage if d.crit_doubles)
        hit_chance = advantage_hit if has_vex else normal_hit
        crit_chance = advantage_crit if has_vex else normal_crit
        nat20_chance = advantage_nat20 if has_vex else normal_nat20
        expected = _expected_per_attack(
            hit_chance,
            crit_chance,
            dice_average,
            crit_extra,
            profile.flat_damage,
        ) + nat20_chance * profile.natural_20_flat_damage
        all_hit = dice_average + profile.flat_damage
        if event.crit_on_hit:
            all_hit += crit_extra
        return hit_chance, crit_chance, expected, all_hit

    rider = event.first_hit_rider
    rider_dice_average = sum(d.average for d in rider.damage) if rider else 0.0
    rider_crit_extra = (
        sum(d.average for d in rider.damage if d.crit_doubles) if rider else 0.0
    )
    rider_hit_damage = rider_dice_average + (rider.flat_damage if rider else 0.0)

    def rider_is_eligible(has_vex: bool) -> bool:
        if rider is None:
            return False
        return rider.eligibility == "any_hit" or (
            rider.eligibility == "advantaged_hit" and has_vex
        )

    def simulate_pattern(
        pattern: tuple[str, ...], start_with_vex: bool
    ) -> tuple[float, float, float, float, dict[tuple[bool, bool], float]]:
        state_distribution = {
            (False, False): 0.0,
            (False, True): 0.0,
            (True, False): 0.0,
            (True, True): 0.0,
        }
        state_distribution[(start_with_vex, False)] = 1.0
        expected = 0.0
        rider_expected_triggers = 0.0
        rider_expected_critical_triggers = 0.0
        rider_expected_damage = 0.0
        for profile_name in pattern:
            profile = profiles.get(profile_name)
            if profile is None:
                raise ValueError(
                    f"Vex sequence {event.name!r} has unknown attack kind/profile {profile_name!r}"
                )
            next_distribution = {
                (False, False): 0.0,
                (False, True): 0.0,
                (True, False): 0.0,
                (True, True): 0.0,
            }
            for (has_vex, rider_used), state_chance in state_distribution.items():
                if not state_chance:
                    continue
                hit_chance, crit_chance, attack_expected, _ = profile_math(
                    profile_name, has_vex
                )
                expected += state_chance * attack_expected
                eligible = not rider_used and rider_is_eligible(has_vex)
                if eligible:
                    rider_expected_triggers += state_chance * hit_chance
                    rider_expected_critical_triggers += state_chance * crit_chance
                    rider_increment = (
                        hit_chance * rider_hit_damage
                        + crit_chance * rider_crit_extra
                    )
                    rider_expected_damage += state_chance * rider_increment
                    expected += state_chance * rider_increment

                # The current state is consumed by this roll. A hit with a Vex
                # profile immediately creates the next state; a miss never does.
                next_distribution[(False, rider_used)] += state_chance * (
                    1 - hit_chance
                )
                next_distribution[(profile.kind == "vex", rider_used or eligible)] += (
                    state_chance * hit_chance
                )
            state_distribution = next_distribution
        return (
            expected,
            rider_expected_triggers,
            rider_expected_critical_triggers,
            rider_expected_damage,
            state_distribution,
        )

    start_distribution = {False: 0.0, True: 0.0}
    start_distribution[event.initial_vex] = 1.0
    round_results: list[VexSequenceRoundResult] = []
    total_all_hit = 0.0
    total_expected = 0.0
    total_count = 0
    total_rider_expected_triggers = 0.0
    total_rider_expected_critical_triggers = 0.0
    total_rider_all_hit_damage = 0.0
    total_rider_expected_damage = 0.0
    all_hit_carried_vex = event.initial_vex
    round_numbers = tuple(round_plan.round_number for round_plan in event.rounds)
    for previous_round, current_round in zip(round_numbers, round_numbers[1:]):
        if current_round <= previous_round:
            raise ValueError(
                f"Vex sequence {event.name!r} round numbers must be strictly increasing; "
                f"got {current_round} after {previous_round}"
            )

    previous_round_number: int | None = None
    for round_plan in event.rounds:
        if (
            previous_round_number is not None
            and round_plan.round_number > previous_round_number + 1
        ):
            start_distribution = {False: 1.0, True: 0.0}
            all_hit_carried_vex = False
        no_vex_pattern = round_plan.sequence_without_vex
        with_vex_pattern = round_plan.sequence_with_vex or no_vex_pattern
        if len(no_vex_pattern) != len(with_vex_pattern):
            raise ValueError(
                f"Vex sequence {event.name!r} round {round_plan.round_number} changes attack count by state"
            )
        if sorted(no_vex_pattern) != sorted(with_vex_pattern):
            raise ValueError(
                f"Vex sequence {event.name!r} round {round_plan.round_number} changes the "
                "vex/other multiset by state; adaptive patterns may only reorder the same attacks"
            )

        round_expected = 0.0
        end_distribution = {False: 0.0, True: 0.0}
        round_start_vex = start_distribution[True]
        round_rider_expected_triggers = 0.0
        round_rider_expected_critical_triggers = 0.0
        round_rider_expected_damage = 0.0
        for starts_with_vex, start_chance in start_distribution.items():
            if not start_chance:
                continue
            pattern = with_vex_pattern if starts_with_vex else no_vex_pattern
            (
                branch_expected,
                branch_rider_expected_triggers,
                branch_rider_expected_critical_triggers,
                branch_rider_expected_damage,
                branch_end,
            ) = simulate_pattern(pattern, starts_with_vex)
            round_expected += start_chance * branch_expected
            round_rider_expected_triggers += (
                start_chance * branch_rider_expected_triggers
            )
            round_rider_expected_critical_triggers += (
                start_chance * branch_rider_expected_critical_triggers
            )
            round_rider_expected_damage += start_chance * branch_rider_expected_damage
            for (has_vex, _), end_chance in branch_end.items():
                end_distribution[has_vex] += start_chance * end_chance

        count = len(no_vex_pattern)
        # ``all-hit`` follows the deterministic no-failure branch and includes
        # a once-per-round rider only if a qualifying attack occurs.
        all_hit_pattern = with_vex_pattern if all_hit_carried_vex else no_vex_pattern
        all_hit_has_vex = all_hit_carried_vex
        round_all_hit = 0.0
        round_rider_all_hit_damage = 0.0
        rider_used = False
        for profile_name in all_hit_pattern:
            profile = profiles[profile_name]
            _, _, _, attack_all_hit = profile_math(profile_name, all_hit_has_vex)
            round_all_hit += attack_all_hit
            if not rider_used and rider_is_eligible(all_hit_has_vex):
                round_rider_all_hit_damage = rider_hit_damage
                if event.crit_on_hit:
                    round_rider_all_hit_damage += rider_crit_extra
                round_all_hit += round_rider_all_hit_damage
                rider_used = True
            all_hit_has_vex = profile.kind == "vex"
        all_hit_carried_vex = all_hit_has_vex
        round_results.append(
            VexSequenceRoundResult(
                round_number=round_plan.round_number,
                count=count,
                sequence_without_vex=no_vex_pattern,
                sequence_with_vex=with_vex_pattern,
                start_vex_chance=round_start_vex,
                end_vex_chance=end_distribution[True],
                first_hit_rider_expected_triggers=round_rider_expected_triggers,
                first_hit_rider_expected_critical_triggers=round_rider_expected_critical_triggers,
                first_hit_rider_all_hit_damage=round_rider_all_hit_damage,
                first_hit_rider_expected_damage=round_rider_expected_damage,
                all_hit_damage=round_all_hit,
                expected_damage=round_expected,
            )
        )
        total_count += count
        total_all_hit += round_all_hit
        total_expected += round_expected
        total_rider_expected_triggers += round_rider_expected_triggers
        total_rider_expected_critical_triggers += round_rider_expected_critical_triggers
        total_rider_all_hit_damage += round_rider_all_hit_damage
        total_rider_expected_damage += round_rider_expected_damage
        start_distribution = end_distribution
        previous_round_number = round_plan.round_number

    return VexSequenceResult(
        name=event.name,
        count=total_count,
        normal_hit_chance=normal_hit,
        advantage_hit_chance=advantage_hit,
        normal_crit_chance=normal_crit,
        advantage_crit_chance=advantage_crit,
        first_hit_rider_name=rider.name if rider else None,
        first_hit_rider_expected_triggers=total_rider_expected_triggers,
        first_hit_rider_expected_critical_triggers=total_rider_expected_critical_triggers,
        first_hit_rider_all_hit_damage=total_rider_all_hit_damage,
        first_hit_rider_expected_damage=total_rider_expected_damage,
        all_hit_damage=total_all_hit,
        expected_damage=total_expected,
        rounds=tuple(round_results),
    )


def save_fail_chance(save_dc: int, save_bonus: float) -> float:
    if floor(save_bonus) != ceil(save_bonus):
        lower = save_fail_chance(save_dc, floor(save_bonus))
        upper = save_fail_chance(save_dc, ceil(save_bonus))
        upper_weight = save_bonus - floor(save_bonus)
        return lower * (1 - upper_weight) + upper * upper_weight
    failures = 0
    for roll in range(1, 21):
        if roll + save_bonus < save_dc:
            failures += 1
    return failures / 20


def calculate_save_event(event: SaveEvent) -> SaveEventResult:
    fail_chance = save_fail_chance(event.save_dc, event.save_bonus)
    full_damage = sum(d.average for d in event.damage) + event.flat_damage
    success_damage = full_damage / 2 if event.on_success == "half" else 0
    expected_per_target = fail_chance * full_damage + (1 - fail_chance) * success_damage
    multiplier = event.count * event.target_count
    return SaveEventResult(
        name=event.name,
        count=event.count,
        target_count=event.target_count,
        save_ability=event.save_ability,
        fail_chance=fail_chance,
        all_failed_damage=multiplier * full_damage,
        expected_damage=multiplier * expected_per_target,
        round_number=event.round_number,
    )


def calculate_direct_event(event: DirectDamageEvent) -> DirectEventResult:
    damage = (sum(d.average for d in event.damage) + event.flat_damage) * event.count * event.target_count
    return DirectEventResult(
        name=event.name,
        count=event.count,
        target_count=event.target_count,
        damage=damage,
        round_number=event.round_number,
    )


def calculate_conditional_event(
    event: ConditionalDamageEvent,
    attack_results_by_name: dict[str, EventResult],
) -> ConditionalEventResult:
    miss_all = 1.0
    for name in event.trigger_event_names:
        result = attack_results_by_name[name]
        miss_all *= result.miss_chance ** result.count
    trigger_chance = 1 - miss_all
    damage = (sum(d.average for d in event.damage) + event.flat_damage) * event.target_count
    return ConditionalEventResult(
        name=event.name,
        trigger_chance=trigger_chance,
        target_count=event.target_count,
        all_triggered_damage=damage,
        expected_damage=trigger_chance * damage,
        round_number=event.round_number,
    )


def calculate_first_hit_rider_event(
    event: FirstHitRiderEvent,
    attack_results_by_name: dict[str, EventResult],
) -> FirstHitRiderResult:
    no_prior_hit = 1.0
    trigger_chance = 0.0
    first_hit_crit_chance = 0.0
    all_hit_is_crit = False
    first_named_attack = True
    for name in event.trigger_event_names:
        result = attack_results_by_name[name]
        if first_named_attack:
            all_hit_is_crit = result.crit_on_hit
            first_named_attack = False
        for _ in range(result.count):
            trigger_chance += no_prior_hit * result.hit_chance
            first_hit_crit_chance += no_prior_hit * result.crit_chance
            no_prior_hit *= result.miss_chance

    dice_average = sum(d.average for d in event.damage)
    crit_extra = sum(d.average for d in event.damage if d.crit_doubles)
    base_damage = dice_average + event.flat_damage
    expected = (trigger_chance * base_damage + first_hit_crit_chance * crit_extra) * event.target_count
    all_triggered = (base_damage + (crit_extra if all_hit_is_crit else 0.0)) * event.target_count
    return FirstHitRiderResult(
        name=event.name,
        trigger_chance=trigger_chance,
        first_hit_crit_chance=first_hit_crit_chance,
        target_count=event.target_count,
        all_triggered_damage=all_triggered,
        expected_damage=expected,
        round_number=event.round_number,
    )


def calculate_first_hit_advantage_sequence_event(
    event: FirstHitAdvantageSequenceEvent,
) -> FirstHitAdvantageSequenceResult:
    """Resolve a same-turn sequence whose first hit enables later Advantage.

    The pre-condition state survives misses only until the first hit.  Once the
    condition is applied, it persists through every remaining attack in this
    event even if one of those later attacks misses.  Nothing carries to a
    different event or round.
    """

    normal_hit, normal_crit = _single_roll_probs(
        event.attack_bonus, event.target_ac, event.crit_min, event.crit_on_hit
    )
    advantage_hit, advantage_crit = _advantage_probs(
        event.attack_bonus, event.target_ac, event.crit_min, event.crit_on_hit
    )
    normal_nat20 = natural_20_chance("normal")
    advantage_nat20 = natural_20_chance("advantage")

    dice_average = sum(d.average for d in event.damage)
    crit_extra = sum(d.average for d in event.damage if d.crit_doubles)
    normal_expected = _expected_per_attack(
        normal_hit,
        normal_crit,
        dice_average,
        crit_extra,
        event.flat_damage,
    ) + normal_nat20 * event.natural_20_flat_damage
    advantage_expected = _expected_per_attack(
        advantage_hit,
        advantage_crit,
        dice_average,
        crit_extra,
        event.flat_damage,
    ) + advantage_nat20 * event.natural_20_flat_damage

    rider_dice_average = sum(d.average for d in event.first_hit_rider_damage)
    rider_crit_extra = sum(
        d.average for d in event.first_hit_rider_damage if d.crit_doubles
    )
    rider_hit_damage = rider_dice_average + event.first_hit_rider_flat_damage
    rider_expected_on_one_normal_roll = (
        normal_hit * rider_hit_damage + normal_crit * rider_crit_extra
    )

    no_prior_hit = 1.0
    expected_damage = 0.0
    rider_expected_damage = 0.0
    first_hit_critical_trigger_chance = 0.0
    for _ in range(event.count):
        expected_damage += (
            no_prior_hit * normal_expected
            + (1 - no_prior_hit) * advantage_expected
        )
        rider_increment = no_prior_hit * rider_expected_on_one_normal_roll
        expected_damage += rider_increment
        rider_expected_damage += rider_increment
        first_hit_critical_trigger_chance += no_prior_hit * normal_crit
        no_prior_hit *= 1 - normal_hit

    condition_trigger_chance = 1 - no_prior_hit
    all_hit_per_attack = dice_average + event.flat_damage
    if event.crit_on_hit:
        all_hit_per_attack += crit_extra
    rider_all_hit = rider_hit_damage + (rider_crit_extra if event.crit_on_hit else 0.0)
    return FirstHitAdvantageSequenceResult(
        name=event.name,
        count=event.count,
        normal_hit_chance=normal_hit,
        advantage_hit_chance=advantage_hit,
        normal_crit_chance=normal_crit,
        advantage_crit_chance=advantage_crit,
        condition_trigger_chance=condition_trigger_chance,
        first_hit_critical_trigger_chance=first_hit_critical_trigger_chance,
        first_hit_rider_name=event.first_hit_rider_name,
        first_hit_rider_all_hit_damage=rider_all_hit,
        first_hit_rider_expected_damage=rider_expected_damage,
        all_hit_damage=event.count * all_hit_per_attack + rider_all_hit,
        expected_damage=expected_damage,
        round_number=event.round_number,
    )


def _poisson_binomial_distribution(probabilities: list[float]) -> list[float]:
    distribution = [1.0]
    for probability in probabilities:
        next_distribution = [0.0] * (len(distribution) + 1)
        for hits, chance in enumerate(distribution):
            next_distribution[hits] += chance * (1 - probability)
            next_distribution[hits + 1] += chance * probability
        distribution = next_distribution
    return distribution


def calculate_hit_pool_event(
    event: HitPoolDamageEvent,
    attack_results_by_name: dict[str, EventResult],
) -> HitPoolEventResult:
    probabilities: list[tuple[float, float, bool]] = []
    for name in event.trigger_event_names:
        result = attack_results_by_name[name]
        probabilities.extend([(result.hit_chance, result.crit_chance, result.crit_on_hit)] * result.count)

    die_sides_sequence = event.die_sides_sequence or (event.die_sides,) * event.dice_count
    dice_count = len(die_sides_sequence)
    used_distribution = [0.0] * (dice_count + 1)
    used_distribution[0] = 1.0
    expected_spent_dice = 0.0
    expected_crit_dice = 0.0
    expected_damage = 0.0
    for hit_chance, crit_chance, _ in probabilities:
        next_distribution = [0.0] * (dice_count + 1)
        for used, state_chance in enumerate(used_distribution):
            if not state_chance:
                continue
            if used >= dice_count:
                next_distribution[used] += state_chance
                continue
            die_average = (die_sides_sequence[used] + 1) / 2
            expected_spent_dice += state_chance * hit_chance
            expected_crit_dice += state_chance * crit_chance
            expected_damage += state_chance * hit_chance * die_average
            if event.crit_doubles:
                expected_damage += state_chance * crit_chance * die_average
            next_distribution[used] += state_chance * (1 - hit_chance)
            next_distribution[used + 1] += state_chance * hit_chance
        used_distribution = next_distribution

    all_spent_dice = min(len(probabilities), dice_count)
    all_hit_damage = 0.0
    used = 0
    for _, _, crit_on_hit in probabilities:
        if used >= all_spent_dice:
            break
        die_average = (die_sides_sequence[used] + 1) / 2
        all_hit_damage += die_average
        if crit_on_hit and event.crit_doubles:
            all_hit_damage += die_average
        used += 1
    return HitPoolEventResult(
        name=event.name,
        dice_count=dice_count,
        expected_spent_dice=expected_spent_dice,
        expected_crit_dice=expected_crit_dice,
        all_spent_dice=all_spent_dice,
        all_hit_damage=all_hit_damage,
        expected_damage=expected_damage,
        round_number=event.round_number,
    )


def calculate_miss_reroll_event(
    event: MissRerollEvent,
    attack_results_by_name: dict[str, EventResult],
    attack_events_by_name: dict[str, AttackEvent],
) -> MissRerollEventResult:
    no_prior_miss_chance = 1.0
    expected_damage = 0.0
    trigger_chance = 0.0

    if event.uses != 1:
        raise ValueError("MissRerollEvent currently supports exactly one reroll use.")

    for name in event.trigger_event_names:
        result = attack_results_by_name[name]
        miss_group_chance = 1 - (1 - result.miss_chance) ** result.count
        trigger_here = no_prior_miss_chance * miss_group_chance
        trigger_chance += trigger_here

        if event.reroll_mode == "one_d20":
            expected_reroll_damage = _expected_damage_after_one_d20_reroll(
                attack_events_by_name[name]
            )
        else:
            expected_reroll_damage = result.expected_damage / result.count if result.count else 0.0
        incremental_damage = expected_reroll_damage - result.miss_damage
        expected_damage += trigger_here * incremental_damage

        no_prior_miss_chance *= 1 - miss_group_chance

    return MissRerollEventResult(
        name=event.name,
        uses=event.uses,
        trigger_chance=trigger_chance,
        all_hit_damage=0.0,
        expected_damage=expected_damage,
        round_number=event.round_number,
    )


def _damage_for_selected_roll(event: AttackEvent, roll: int) -> float:
    hit, crit = _is_hit_and_crit(
        roll,
        event.attack_bonus,
        event.target_ac,
        event.crit_min,
        event.crit_on_hit,
    )
    if not hit:
        return event.miss_damage
    dice_average = sum(d.average for d in event.damage)
    crit_extra = sum(d.average for d in event.damage if d.crit_doubles) if crit else 0.0
    natural_20_extra = event.natural_20_flat_damage if roll == 20 else 0.0
    crit_flat = event.crit_flat_damage if crit else 0.0
    return dice_average + event.flat_damage + crit_extra + crit_flat + natural_20_extra


def _expected_damage_after_one_d20_reroll(event: AttackEvent) -> float:
    """Expected damage after rerolling one die of a missed attack roll.

    Under Advantage or Disadvantage, the retained d20 still participates in the
    final roll. Initial states are therefore conditioned on the attack having
    missed before the lower die is rerolled, matching the 2024 reroll rule.
    """

    if event.advantage == "normal":
        initial_states = tuple((roll,) for roll in range(1, 21))
    else:
        initial_states = tuple((a, b) for a in range(1, 21) for b in range(1, 21))

    missed_states: list[tuple[int, ...]] = []
    for state in initial_states:
        selected = state[0]
        if event.advantage == "advantage":
            selected = max(state)
        elif event.advantage == "disadvantage":
            selected = min(state)
        hit, _ = _is_hit_and_crit(
            selected,
            event.attack_bonus,
            event.target_ac,
            event.crit_min,
            event.crit_on_hit,
        )
        if not hit:
            missed_states.append(state)

    if not missed_states:
        return event.miss_damage

    total_damage = 0.0
    outcomes = 0
    for state in missed_states:
        retained = None if len(state) == 1 else max(state)
        for reroll in range(1, 21):
            if event.advantage == "advantage":
                selected = max(retained, reroll)
            elif event.advantage == "disadvantage":
                selected = min(retained, reroll)
            else:
                selected = reroll
            total_damage += _damage_for_selected_roll(event, selected)
            outcomes += 1
    return total_damage / outcomes


def calculate_routine(routine: DamageRoutine) -> RoutineResult:
    attack_events_by_name = {event.name: event for event in routine.events}
    miss_advantage_sequence_events: tuple[MissAdvantageSequenceResult, ...] = ()
    sequence_hit_pool_events: tuple[HitPoolEventResult, ...] | None = None
    sequence_miss_reroll_events: tuple[MissRerollEventResult, ...] | None = None
    if routine.miss_advantage_sequence_events:
        if len(routine.miss_advantage_sequence_events) != 1:
            raise ValueError("miss-Advantage modeling currently supports one sequence per routine")
        sequence = routine.miss_advantage_sequence_events[0]
        hit_pool_event = routine.hit_pool_events[0] if routine.hit_pool_events else None
        miss_reroll_event = (
            routine.miss_reroll_events[0] if routine.miss_reroll_events else None
        )
        baseline = _simulate_miss_advantage_sequence(
            sequence,
            attack_events_by_name,
            hit_pool_event=hit_pool_event,
        )
        reroll_increment = 0.0
        reroll_trigger_chance = 0.0
        sequence_rounds = list(baseline.round_results)
        if miss_reroll_event is not None:
            with_reroll = _simulate_miss_advantage_sequence(
                sequence,
                attack_events_by_name,
                hit_pool_event=hit_pool_event,
                miss_reroll_event=miss_reroll_event,
            )
            reroll_increment = with_reroll.expected_damage - baseline.expected_damage
            reroll_trigger_chance = with_reroll.reroll_trigger_chance
            sequence_miss_reroll_events = (
                MissRerollEventResult(
                    name=miss_reroll_event.name,
                    uses=miss_reroll_event.uses,
                    trigger_chance=reroll_trigger_chance,
                    all_hit_damage=0.0,
                    expected_damage=reroll_increment,
                    round_number=miss_reroll_event.round_number,
                ),
            )
            for index, round_result in enumerate(sequence_rounds):
                if round_result.round_number == miss_reroll_event.round_number:
                    sequence_rounds[index] = replace(
                        round_result,
                        expected_damage=round_result.expected_damage + reroll_increment,
                    )
                    break

        sequence_results_by_name = {
            event.name: event for event in baseline.event_results
        }
        events = tuple(
            sequence_results_by_name.get(event.name, calculate_event(event))
            for event in routine.events
        )
        attack_results_by_name = {event.name: event for event in events}
        if hit_pool_event is not None:
            ordinary_hit_pool = calculate_hit_pool_event(
                hit_pool_event,
                attack_results_by_name,
            )
            sequence_hit_pool_events = (
                replace(
                    ordinary_hit_pool,
                    expected_spent_dice=baseline.hit_pool_expected_spent_dice,
                    expected_crit_dice=baseline.hit_pool_expected_crit_dice,
                    expected_damage=baseline.hit_pool_expected_damage,
                ),
            )
        miss_advantage_sequence_events = (
            MissAdvantageSequenceResult(
                name=sequence.name,
                count=sum(event.count for event in baseline.event_results),
                initial_advantage=sequence.initial_advantage,
                expected_empowered_attacks=baseline.expected_empowered_attacks,
                reroll_increment=reroll_increment,
                all_hit_damage=baseline.all_hit_damage,
                expected_damage=baseline.expected_damage + reroll_increment,
                rounds=tuple(sequence_rounds),
            ),
        )
    else:
        events = tuple(calculate_event(event) for event in routine.events)
        attack_results_by_name = {event.name: event for event in events}
    vex_events = tuple(calculate_vex_chain_event(event) for event in routine.vex_events)
    vex_sequence_events = tuple(
        calculate_vex_sequence_event(event) for event in routine.vex_sequence_events
    )
    save_events = tuple(calculate_save_event(event) for event in routine.save_events)
    direct_events = tuple(calculate_direct_event(event) for event in routine.direct_events)
    conditional_events = tuple(calculate_conditional_event(event, attack_results_by_name) for event in routine.conditional_events)
    first_hit_rider_events = tuple(
        calculate_first_hit_rider_event(event, attack_results_by_name) for event in routine.first_hit_rider_events
    )
    first_hit_advantage_events = tuple(
        calculate_first_hit_advantage_sequence_event(event)
        for event in routine.first_hit_advantage_events
    )
    hit_pool_events = sequence_hit_pool_events or tuple(
        calculate_hit_pool_event(event, attack_results_by_name)
        for event in routine.hit_pool_events
    )
    miss_reroll_events = sequence_miss_reroll_events or tuple(
        calculate_miss_reroll_event(
            event,
            attack_results_by_name,
            attack_events_by_name,
        )
        for event in routine.miss_reroll_events
    )
    all_hit_damage = (
        sum(event.all_hit_damage for event in events)
        + sum(event.all_hit_damage for event in vex_events)
        + sum(event.all_hit_damage for event in vex_sequence_events)
        + sum(event.all_failed_damage for event in save_events)
        + sum(event.damage for event in direct_events)
        + sum(event.all_triggered_damage for event in conditional_events)
        + sum(event.all_triggered_damage for event in first_hit_rider_events)
        + sum(event.all_hit_damage for event in first_hit_advantage_events)
        + sum(event.all_hit_damage for event in hit_pool_events)
        + sum(event.all_hit_damage for event in miss_reroll_events)
    )
    expected_damage = (
        sum(event.expected_damage for event in events)
        + sum(event.expected_damage for event in vex_events)
        + sum(event.expected_damage for event in vex_sequence_events)
        + sum(event.expected_damage for event in save_events)
        + sum(event.damage for event in direct_events)
        + sum(event.expected_damage for event in conditional_events)
        + sum(event.expected_damage for event in first_hit_rider_events)
        + sum(event.expected_damage for event in first_hit_advantage_events)
        + sum(event.expected_damage for event in hit_pool_events)
        + sum(event.expected_damage for event in miss_reroll_events)
    )
    round_totals: dict[int, list[float]] = {}

    def add_round(round_number: int, all_hit: float, expected: float) -> None:
        totals = round_totals.setdefault(round_number, [0.0, 0.0])
        totals[0] += all_hit
        totals[1] += expected

    for event in events:
        add_round(event.round_number, event.all_hit_damage, event.expected_damage)
    for event in vex_events:
        add_round(event.round_number, event.all_hit_damage, event.expected_damage)
    for event in vex_sequence_events:
        for round_result in event.rounds:
            add_round(
                round_result.round_number,
                round_result.all_hit_damage,
                round_result.expected_damage,
            )
    for event in save_events:
        add_round(event.round_number, event.all_failed_damage, event.expected_damage)
    for event in direct_events:
        add_round(event.round_number, event.damage, event.damage)
    for event in conditional_events:
        add_round(event.round_number, event.all_triggered_damage, event.expected_damage)
    for event in first_hit_rider_events:
        add_round(event.round_number, event.all_triggered_damage, event.expected_damage)
    for event in first_hit_advantage_events:
        add_round(event.round_number, event.all_hit_damage, event.expected_damage)
    for event in hit_pool_events:
        add_round(event.round_number, event.all_hit_damage, event.expected_damage)
    for event in miss_reroll_events:
        add_round(event.round_number, event.all_hit_damage, event.expected_damage)

    ledger = routine.execution
    event_horizon = max(round_totals, default=1)
    horizon_rounds = max(ledger.damage_rounds if ledger else event_horizon, event_horizon, 1)
    round_results = tuple(
        RoundDamageResult(
            round_number=round_number,
            all_hit_damage=round_totals.get(round_number, [0.0, 0.0])[0],
            expected_damage=round_totals.get(round_number, [0.0, 0.0])[1],
        )
        for round_number in range(1, horizon_rounds + 1)
    )
    steady_state_dpr = round_results[-1].expected_damage
    setup_amortized_dpr = expected_damage / horizon_rounds
    cold_start_dpr = setup_amortized_dpr if not ledger or ledger.precombat_setup_rounds == 0 else None
    if routine.burst_window == "prebuffed":
        scored_dpr = steady_state_dpr
    else:
        scored_dpr = setup_amortized_dpr
    return RoutineResult(
        name=routine.name,
        all_hit_damage=all_hit_damage,
        expected_damage=expected_damage,
        steady_state_dpr=steady_state_dpr,
        setup_amortized_dpr=setup_amortized_dpr,
        cold_start_dpr=cold_start_dpr,
        scored_dpr=scored_dpr,
        rounds=round_results,
        range_band=routine.range_band,
        burst_window=routine.burst_window,
        recovery=routine.recovery,
        setup=routine.setup,
        resources=routine.resources,
        events=events,
        vex_events=vex_events,
        vex_sequence_events=vex_sequence_events,
        save_events=save_events,
        direct_events=direct_events,
        conditional_events=conditional_events,
        first_hit_rider_events=first_hit_rider_events,
        first_hit_advantage_events=first_hit_advantage_events,
        miss_advantage_sequence_events=miss_advantage_sequence_events,
        hit_pool_events=hit_pool_events,
        miss_reroll_events=miss_reroll_events,
        notes=routine.notes,
    )
