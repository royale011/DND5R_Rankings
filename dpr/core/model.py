from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal


AdvantageState = Literal["normal", "advantage", "disadvantage"]
BurstWindow = Literal["cold_start", "prebuffed", "setup_amortized", "sustained"]
Recovery = Literal["long_rest", "short_rest", "dawn", "encounter_low_cost", "sustained", "at_will"]
SaveOutcome = Literal["half", "none"]
SaveAbility = Literal["str", "dex", "con", "int", "wis", "cha"]
DprCategory = Literal[
    "close_burst",
    "close_sustained",
    "close_aoe",
    "ranged_burst",
    "ranged_sustained",
    "ranged_aoe",
]
AssumptionVariant = Literal["default", "item_ceiling", "condition_ceiling"]
CalibrationRole = Literal["primary", "peak_only"]
ExecutionPhase = Literal["precombat", "combat"]
ResourceTiming = Literal["preparation", "setup", "damage"]
ResourceKind = Literal["spell_slot", "feature", "charge", "item", "other"]
ActionType = Literal["attack", "magic", "other"]
RerollMode = Literal["attack_roll", "one_d20"]
VexAttackKind = Literal["vex", "other"]
VexRiderEligibility = Literal["any_hit", "advantaged_hit"]


@dataclass(frozen=True)
class DamageDice:
    """A group of dice in a damage expression."""

    count: int
    sides: int
    crit_doubles: bool = True
    label: str = ""
    minimum_roll: int = 1

    @property
    def average(self) -> float:
        if self.minimum_roll > 1:
            return self.count * sum(max(roll, self.minimum_roll) for roll in range(1, self.sides + 1)) / self.sides
        return self.count * (self.sides + 1) / 2


@dataclass(frozen=True)
class AttackEvent:
    """Repeated attack roll event with the same damage and hit math."""

    name: str
    count: int
    attack_bonus: int
    damage: tuple[DamageDice, ...] = ()
    flat_damage: float = 0.0
    advantage: AdvantageState = "normal"
    target_ac: float = 19
    crit_min: int = 20
    crit_on_hit: bool = False
    miss_damage: float = 0.0
    crit_flat_damage: float = 0.0
    natural_20_flat_damage: float = 0.0
    round_number: int = 1


@dataclass(frozen=True)
class VexChainEvent:
    """Sequential Vex attacks where each hit grants Advantage to the next attack."""

    name: str
    count: int
    attack_bonus: int
    damage: tuple[DamageDice, ...] = ()
    flat_damage: float = 0.0
    target_ac: float = 19
    crit_min: int = 20
    crit_on_hit: bool = False
    initial_advantage: bool = False
    natural_20_flat_damage: float = 0.0
    round_number: int = 1


@dataclass(frozen=True)
class VexSequenceRound:
    """One round of a stateful Vex sequence.

    ``sequence_without_vex`` is used when no Vex-granted Advantage survives
    from the preceding round. ``sequence_with_vex`` may declare a different
    legal attack order when that state does survive; an empty tuple reuses the
    no-Vex order. Every attack consumes any current Vex state, and a successful
    ``"vex"`` attack creates the state for the next attack.

    Round plans must be declared in strictly increasing order. A gap of one or
    more omitted turns is legal, but any carried Vex state expires before the
    next declared round because its "before the end of your next turn" window
    has passed. The two state-dependent patterns may only reorder the same
    multiset of attacks; they cannot silently swap one attack/profile for
    another. Without named profiles, the legacy tokens are ``"vex"`` and
    ``"other"``.
    """

    round_number: int
    sequence_without_vex: tuple[str, ...]
    sequence_with_vex: tuple[str, ...] = ()


@dataclass(frozen=True)
class VexAttackProfile:
    """One named attack inside a heterogeneous Vex sequence.

    When a sequence declares profiles, its round tokens name these profiles
    instead of using the legacy ``"vex"``/``"other"`` tokens. Hit math remains
    common to the sequence, while weapon dice, flat damage, natural-20 damage,
    and whether the hit recreates Vex can differ by attack.
    """

    name: str
    kind: VexAttackKind
    damage: tuple[DamageDice, ...] = ()
    flat_damage: float = 0.0
    natural_20_flat_damage: float = 0.0


@dataclass(frozen=True)
class VexFirstHitRider:
    """A once-per-round rider on the first qualifying hit in a Vex sequence."""

    name: str
    damage: tuple[DamageDice, ...] = ()
    flat_damage: float = 0.0
    eligibility: VexRiderEligibility = "any_hit"


@dataclass(frozen=True)
class VexSequenceEvent:
    """A multi-round, attack-ordered Vex routine with bounded state carryover.

    Adjacent declared rounds carry the exact end-state distribution. Sparse
    rounds reset it, and non-increasing round numbers are invalid.
    """

    name: str
    attack_bonus: int
    rounds: tuple[VexSequenceRound, ...]
    damage: tuple[DamageDice, ...] = ()
    flat_damage: float = 0.0
    target_ac: float = 19
    crit_min: int = 20
    crit_on_hit: bool = False
    natural_20_flat_damage: float = 0.0
    initial_vex: bool = False
    attack_profiles: tuple[VexAttackProfile, ...] = ()
    first_hit_rider: VexFirstHitRider | None = None


@dataclass(frozen=True)
class SaveEvent:
    """Repeated save-based damage event with the same DC and damage math."""

    name: str
    count: int
    save_dc: int
    save_bonus: float
    damage: tuple[DamageDice, ...] = ()
    flat_damage: float = 0.0
    on_success: SaveOutcome = "half"
    target_count: int = 1
    round_number: int = 1
    save_ability: SaveAbility | None = None


@dataclass(frozen=True)
class DirectDamageEvent:
    """Damage that is already conditional on another routine step succeeding."""

    name: str
    count: int
    damage: tuple[DamageDice, ...] = ()
    flat_damage: float = 0.0
    target_count: int = 1
    round_number: int = 1


@dataclass(frozen=True)
class ConditionalDamageEvent:
    """Damage that is applied if at least one named attack event hits."""

    name: str
    trigger_event_names: tuple[str, ...]
    damage: tuple[DamageDice, ...] = ()
    flat_damage: float = 0.0
    target_count: int = 1
    round_number: int = 1


@dataclass(frozen=True)
class FirstHitRiderEvent:
    """A once-per-routine rider applied to the first successful triggering attack."""

    name: str
    trigger_event_names: tuple[str, ...]
    damage: tuple[DamageDice, ...] = ()
    flat_damage: float = 0.0
    target_count: int = 1
    round_number: int = 1


@dataclass(frozen=True)
class FirstHitAdvantageSequenceEvent:
    """Identical attacks where the first hit grants persistent later-attack Advantage.

    The condition begins only after the first successful attack and lasts for
    the rest of this event's same-turn sequence.  An optional damage rider is
    applied to that first hit.  This models effects such as Eldritch Smite's
    no-save Prone rider without granting Advantage to the triggering attack or
    carrying the condition into a later turn.
    """

    name: str
    count: int
    attack_bonus: int
    damage: tuple[DamageDice, ...] = ()
    flat_damage: float = 0.0
    target_ac: float = 19
    crit_min: int = 20
    crit_on_hit: bool = False
    natural_20_flat_damage: float = 0.0
    first_hit_rider_name: str = ""
    first_hit_rider_damage: tuple[DamageDice, ...] = ()
    first_hit_rider_flat_damage: float = 0.0
    round_number: int = 1


@dataclass(frozen=True)
class MissAdvantageSequenceEvent:
    """Ordered same-target attacks where a miss empowers the next attack.

    The named :class:`AttackEvent` groups are expanded in the declared order.
    A final miss grants Advantage to the next attack roll against the same
    target; that state is consumed by the next roll and is recreated if that
    roll also misses.  State carries into an adjacent modeled round, but a gap
    of one or more omitted turns clears it at the start of the next declared
    round.  This is a reusable model for XPHB Fighter ``Studied Attacks`` and
    equivalent miss-to-next-Advantage mechanics.
    """

    name: str
    trigger_event_names: tuple[str, ...]
    initial_advantage: bool = False


@dataclass(frozen=True)
class HitPoolDamageEvent:
    """Limited damage dice that can be spent only on successful hits."""

    name: str
    trigger_event_names: tuple[str, ...]
    dice_count: int
    die_sides: int
    crit_doubles: bool = True
    die_sides_sequence: tuple[int, ...] = ()
    round_number: int = 1


@dataclass(frozen=True)
class MissRerollEvent:
    """A limited reroll that can be spent on one missed attack."""

    name: str
    trigger_event_names: tuple[str, ...]
    uses: int = 1
    round_number: int = 1
    reroll_mode: RerollMode = "attack_roll"


@dataclass(frozen=True)
class ResourceUse:
    """A consumed resource in one execution of a routine."""

    name: str
    amount: float = 1.0
    available: float | None = None
    recovery: Recovery = "at_will"
    timing: ResourceTiming = "damage"
    kind: ResourceKind = "feature"
    phase: ExecutionPhase = "combat"
    round_number: int = 1
    pool: str = ""


@dataclass(frozen=True)
class ActionRound:
    """Actions committed in one precombat or combat round."""

    phase: ExecutionPhase
    round_number: int
    actions: tuple[str, ...] = ()
    action_types: tuple[ActionType, ...] = ()
    bonus_actions: tuple[str, ...] = ()
    reactions: tuple[str, ...] = ()
    extra_action_sources: tuple[str, ...] = ()
    extra_action_allowed_types: tuple[tuple[ActionType, ...], ...] = ()
    movement: str = ""
    notes: tuple[str, ...] = ()


@dataclass(frozen=True)
class ExecutionLedger:
    """Structured action, preparation, duration, and resource accounting."""

    rounds: tuple[ActionRound, ...]
    precombat_setup_rounds: int = 0
    combat_setup_rounds: int = 0
    damage_rounds: int = 1
    preparation_time: str = "none"
    duration: str = "instantaneous"
    concentration: bool = False
    resource_uses: tuple[ResourceUse, ...] = ()
    target_access: str = ""
    failure_points: tuple[str, ...] = ()


@dataclass(frozen=True)
class DamageRoutine:
    """A complete damage routine for one turn or one repeated round."""

    name: str
    burst_window: BurstWindow
    recovery: Recovery
    range_band: str
    setup: str
    events: tuple[AttackEvent, ...] = ()
    vex_events: tuple[VexChainEvent, ...] = ()
    vex_sequence_events: tuple[VexSequenceEvent, ...] = ()
    save_events: tuple[SaveEvent, ...] = ()
    direct_events: tuple[DirectDamageEvent, ...] = ()
    conditional_events: tuple[ConditionalDamageEvent, ...] = ()
    first_hit_rider_events: tuple[FirstHitRiderEvent, ...] = ()
    first_hit_advantage_events: tuple[FirstHitAdvantageSequenceEvent, ...] = ()
    miss_advantage_sequence_events: tuple[MissAdvantageSequenceEvent, ...] = ()
    hit_pool_events: tuple[HitPoolDamageEvent, ...] = ()
    miss_reroll_events: tuple[MissRerollEvent, ...] = ()
    category: DprCategory | None = None
    level: int | None = None
    resources: tuple[str, ...] = ()
    notes: tuple[str, ...] = field(default_factory=tuple)
    option_name: str = ""
    variant: AssumptionVariant = "default"
    exclude_from_calibration: bool = False
    calibration_role: CalibrationRole = "primary"
    execution: ExecutionLedger | None = None
    ex_realized: bool = False
    ex_impact: str = ""
