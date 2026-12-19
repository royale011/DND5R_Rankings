"""VEoR chapter 4. Local travel and collection, not a full expedition or an award for merely arriving."""

from dataclasses import dataclass, replace
from fractions import Fraction as F
from functools import lru_cache
from itertools import product

from .chain_catalog import require
from .field_challenges import Check, probability
from .social_actions import assign, flags


@lru_cache(None)
def travel(check, helped=False):
    """One known leg, no invented scale on map 4.1. Mist penalizes navigation."""
    flags(helped)
    single = probability(check._replace(advantage=False), 15)
    p = single if check.advantage or helped else single**2
    hours = [F(0)] * 17
    for a, b in product(range(1, 5), repeat=2):
        hours[a + b] += p / 16
        hours[(a + b) * 2] += (1 - p) / 16
    require(sum(hours) == 1, "journey mass")
    return p, sum(i * w for i, w in enumerate(hours)), sum(hours[9:])


def navigation(team, helped=False):
    people = tuple(e.seat.actor for e in team)
    i, _ = assign(people, ("Survival",))
    eligible = any(j != i and a["Survival"].trained for j, a in enumerate(people))
    return travel(people[i]["Survival"], helped and eligible)


@dataclass(frozen=True)
class Engine:
    # The caller supplies actual access, timing and consumption. An invitation
    # from Landro does not hand the id crystal to anyone.
    present: bool = True
    awake: bool = True
    has_crystal: bool = False
    consent: bool = False
    suppress_until: int | None = None
    removed: int | None = None
    held: bool = False
    alert: bool = False
    elapsed: int = 0

    def __post_init__(self):
        flags(self.present, self.awake, self.has_crystal, self.consent, self.held, self.alert)
        require(
            all(x is None or type(x) is int and x >= 0 for x in (self.removed, self.suppress_until)),
            "unknown engine clock",
        )
        require(
            type(self.elapsed) is int
            and self.elapsed >= 0
            and (self.removed is None or self.removed <= self.elapsed),
            "future event",
        )
        require(not self.held or self.removed is not None, "rod still bound")
        require(self.removed is None or self.alert, "sentinels inactive")
        require(self.awake or self.removed is not None, "incomplete transfer")

    def view(self, now):
        require(type(now) is int and now >= self.elapsed, "time reversal")
        return {
            "retrieved": self.held,
            "advance": self.held,
            "barrier": self.removed is None,
            "sentinels": self.alert,
            "detonation": None if self.removed is None else self.removed + 10,
            "expired": self.removed is not None and now >= self.removed + 10,
        }


def act(state, now, move, *, check=None, slot=None, damage=None, can_hold=True):
    """One action. 'Touch' takes one save and pays both successful and failed damage."""
    flags(can_hold)
    current = state.view(now)
    state = replace(state, elapsed=now)
    require(state.present and not current["expired"] and not state.held, "no action in room")
    if move == "damage-sentinel":
        return replace(state, alert=True), 0
    if move == "pick-up":
        require(state.removed is not None and can_hold, "nothing in reach")
        return replace(state, held=True), 0
    require(state.removed is None, "already detached")
    if move == "transfer":
        require(state.awake and state.has_crystal and state.consent, "no transfer")
        return replace(state, awake=False, removed=now, alert=True, has_crystal=False), 0
    if move == "dispel":
        require(type(check) is int and type(slot) is int and 3 <= slot <= 9, "need a paid casting")
        return replace(state, suppress_until=now + 10) if check >= 14 else state, 0
    require(move == "touch" and can_hold, "no collection")
    if state.suppress_until is not None and now < state.suppress_until:
        require(check is None and damage is None, "no save during suppression")
        return replace(state, removed=now, held=True, alert=True), 0
    require(type(check) is int and type(damage) is int and 2 <= damage <= 20, "missing save or damage")
    if check < 15:
        return state, damage
    return replace(state, removed=now, held=True, alert=True), damage // 2


def dispel_choice(team):
    # Prefer the lowest payable slot, then the best known modifier. Never pick
    # an actor from a different hand. Slot inventory is the stated control.
    ready = [(s.slot, -s.casting, i) for i, s in enumerate(team) if s.slot is not None]
    return min(ready)[2] if ready else None


def paid(entry):
    require(
        entry.charges > 0
        and entry.source in ("ordinary", "pact")
        and entry.casting is not None
        and type(entry.slot) is int
        and entry.slot >= 3,
        "missing cast",
    )
    if entry.source == "ordinary":
        slots = list(entry.seat.escape[1])
        require(len(slots) >= entry.slot and slots[entry.slot - 1] == entry.charges, "slot unavailable")
        slots[entry.slot - 1] -= 1
        return tuple(slots)
    # Pact charges are tracked separately on multiclass manuscripts.
    require(entry.slot == 5 and entry.charges > 0, "missing pact magic")
    return entry.charges - 1


@lru_cache(None)
def touch_trial(wis):
    # No one is told whether the first roll will fail. After a visible failure
    # a different willing person may take an action. Each exposed once at most.
    fail = F(1)
    attempts = harm = F(0)
    for modifier in sorted(wis, reverse=True):
        success = probability(Check(modifier), 15)
        attempts += fail
        # Mean 2d10 is 11. Halving and rounding down gives 5.25.
        harm += fail * (success * F(21, 4) + (1 - success) * 11)
        fail *= 1 - success
    return 1 - fail, attempts, harm


def trial(team):
    p, journey, long = navigation(team)
    _, aided, _ = navigation(team, True)
    wis = tuple(x.seat.wis_save for x in team)
    solo = touch_trial((max(wis),))[0]
    group, acts, harm = touch_trial(wis)
    choice = dispel_choice(team)
    clean = F(0)
    if choice is not None:
        caster = team[choice]
        paid(caster)
        clean = probability(Check(caster.casting), 14)
    people = tuple(e.seat.actor for e in team)
    watch = people[assign(people, ("Perception",))[0]]["Perception"]
    low8, stop8, _, _ = wounded(wis, 8)
    low12, stop12, _, _ = wounded(wis, 12)
    require(wounded(wis, 21) == (group, F(0), 1 - group, harm), "wrong damage distribution")
    repeated, pause, attempts, damage = rotate(wis, 21)
    lowRepeated, lowPause, _, _ = rotate(wis, 8)
    return {
        "repeat": repeated,
        "repeatPause": pause,
        "repeatActions": attempts,
        "repeatHarm": damage,
        "repeat8": lowRepeated,
        "repeatPause8": lowPause,
        "afterRepeat": clean + (1 - clean) * repeated,
        "hp8": low8,
        "pause8": stop8,
        "afterCast8": clean + (1 - clean) * low8,
        "afterPause8": (1 - clean) * stop8,
        "hp12": low12,
        "pause12": stop12,
        "afterCast12": clean + (1 - clean) * low12,
        "afterPause12": (1 - clean) * stop12,
        "navigate": p,
        "hours": journey,
        "overEight": long,
        "helpHours": aided,
        "findCrystal": probability(watch, 11),
        "noticeWalls": probability(watch, 17),
        "firstTouch": solo,
        "fourTurns": group,
        "touches": acts,
        "psychic": harm,
        "cast": F(choice is not None),
        "safeGrab": clean,
        "afterCast": clean + (1 - clean) * group,
        "afterHarm": (1 - clean) * harm,
        "actions": int(choice is not None) + clean + (1 - clean) * acts,
    }


@lru_cache(None)
def wounded(wis, hp):
    """One approach per person, in a fixed order. Pause for care at the first collapse.

    An incapacitated successful toucher cannot be assumed to leave holding the rod.
    Keep such cases open rather than assigning a second unproved grab.
    """
    require(type(hp) is int and hp > 0 and len(wis) == 4, "four conscious participants")
    passed = sum((a + b) // 2 >= hp for a, b in product(range(1, 11), repeat=2))
    failed = sum(a + b >= hp for a, b in product(range(1, 11), repeat=2))
    next_actor = F(1)
    done = down = damage = F(0)
    for modifier in sorted(wis, reverse=True):
        save = probability(Check(modifier), 15)
        done += next_actor * save * (1 - F(passed, 100))
        down += next_actor * (save * passed + (1 - save) * failed) / 100
        damage += next_actor * (save * F(21, 4) + (1 - save) * 11)
        next_actor *= (1 - save) * (1 - F(failed, 100))
    require(done + down + next_actor == 1, "lost injury branch")
    return done, down, next_actor, damage


@lru_cache(None)
def one_volunteer(mod, hp, threshold):
    """Return grab, interrupted, handoff, expected actions and raw HP damage.

    The next action is offered only after a visible failure. No future roll
    affects the decision to continue. Every failed touch costs at least 2 HP.
    """
    require(type(hp) is int and type(threshold) is int and 0 <= threshold < hp <= 100, "bad retreat reserve")
    p = probability(Check(mod), 15)
    result = [F() for _ in range(5)]
    result[3] = F(1)
    result[4] = p * F(21, 4) + (1 - p) * 11
    for damage in range(2, 21):
        w = F(10 - abs(damage - 11), 100)
        result[int(damage // 2 >= hp)] += w * p
        lost = w * (1 - p)
        remaining = hp - damage
        if remaining <= 0:
            result[1] += lost
        elif remaining <= threshold:
            result[2] += lost
        else:
            for i, v in enumerate(one_volunteer(mod, remaining, threshold)):
                result[i] += lost * v
    require(sum(result[:3]) == 1, "lost personal outcome")
    return tuple(result)


@lru_cache(None)
def rotate(wis, hp):
    """Sensitivity: after a miss, hand over at half of entry HP, not a fixed retry count."""
    require(len(wis) == 4, "missing volunteer")
    done = paused = actions = damage = F()
    reach = F(1)
    for save in sorted(wis, reverse=True):
        won, down, next_person, n, raw = one_volunteer(save, hp, hp // 2)
        done += reach * won
        paused += reach * down
        actions += reach * n
        damage += reach * raw
        reach *= next_person
    require(done + paused + reach == 1, "lost team outcome")
    return done, paused, actions, damage
