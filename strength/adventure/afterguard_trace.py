"""Capture the last uninterrupted stable interval without replacing the original combat."""

from collections import Counter
from contextlib import contextmanager
from copy import deepcopy
from unittest.mock import patch

from . import afterguard_policy as policy
from . import sortie_clock as clock
from . import sortie_guard as guard
from . import sortie_return as travel
from . import sortie_trials as trials
from .chain_catalog import require
from .fort_field import Field
from .rescue_targets import Casualty
from .roles_actions import Fort

ROLL = Field.roll
SAVE = Fort.after_battle
STABLE = Casualty.stabilize


@contextmanager
def track():
    captures = []
    now = [None]

    def stabilize(life):
        STABLE(life)
        if now[0] is not None:
            life.afterguard_since = now[0].tick

    def save(g):
        now[0] = g
        SAVE(g)
        if not hasattr(g, "office") and hasattr(g, "courier"):
            captures.append((g, deepcopy(g), {}))

    def roll(g, name, n=20):
        now[0] = g
        if name.startswith("stable/") and n == 4 and g.finished == "cleared" and hasattr(g, "courier"):
            if not captures or captures[-1][0] is not g:
                captures.append((g, deepcopy(g), {}))
            key = name.split("/")[1]
            slot = getattr(g, "boss", len(g.party)) if key == "Nor" else int(key)
            require(slot not in captures[-1][2], "two recoveries from one interval")
            value = ROLL(g, name, n)
            captures[-1][2][slot] = value
            return value
        return ROLL(g, name, n)

    with (
        patch.object(Fort, "after_battle", save),
        patch.object(Casualty, "stabilize", stabilize),
        patch.object(Field, "roll", roll),
    ):
        yield captures


def cleared_at(g):
    return g.battle_end if hasattr(g, "battle_end") else g.start + g.record["combatRounds"]


def before_wait(saved):
    original, g, rolls = saved
    # The prefix predates all post-combat lock tests. Recover the actually
    # spent attempts separately, never transplant HP, time, or actions.
    g.access_rolls = {
        k: v
        for k, v in original.dice.cache.items()
        if isinstance(k[0], str) and ("/push/" in k[0] or "/lock/" in k[0])
    }
    if not hasattr(g, "boss"):
        g.departed_ids = set()
        if not hasattr(g.room, "shots"):
            g.room.shots = Counter()
        guard.bridge(g, "opening")
    events = {}
    for i, p in enumerate(g.party):
        if not p.active or not p.life.stable:
            continue
        require(not p.hp and not p.life.dead and p.i == i, "not stable on site")
        began = getattr(p.life, "afterguard_since", None)
        require(began is not None and 0 <= began <= g.tick, "missing actual stabilization")
        die = rolls[i] if i in rolls else g.dice.d(f"vigil/stable/{i}", 4)
        events[i] = (began, die, policy.due(began, die))
    require(rolls.keys() <= events.keys(), "changed patients")
    return g, events


def reproduce(args, key, control, source):
    seed, name, mode = key
    record, old = source
    with track() as log:
        split = trials.snapshot.recover(args, control, extra=name in trials.bank.trial.more.PACKAGES)
        require(split.previous == old, "new opening")
        if not record:
            g = split.field
            require(g.finished == "cleared" and len(log) == 1 and log[0][0] is g, "first clearance missing")
            require(len(log[0][2]) == int(bool(g.record["waitHours"])), "missing first roll")
            return log[0]
        require(split.origin == record[0] and split.previous == record[1], "retreat changed")
        log.clear()
        g = clock.continue_field(split)
        g.battle_end = g.tick
        travel.after_clear(g)
        if not log:
            log.append((g, deepcopy(g), {}))
        met = travel.delivered(g, travel.keeper(split)) if not split.evacuated else 0
        current = trials.tally(g, split, None, met)
        past = record[-1]["wait"]
        require(
            all(
                current[k] == past[k]
                for k in ("stop", "tick", "safe", "dead", "met", "courier", "woke", "norHP", "recovered")
            ),
            f"earlier receipt {seed} {name} {mode}",
        )
        require(len(log) == 1 and len(log[0][2]) == past["woke"], "lost prior time")
        return log[0]
