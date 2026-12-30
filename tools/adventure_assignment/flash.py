"""Flash of Genius (EFA 7) for an observed failed ability check.
No encounter, destination, rank or check margin is available to this decision.
"""

from dataclasses import dataclass, replace


@dataclass(frozen=True, slots=True)
class Window:
    actor: int
    level: int
    awake: bool
    reaction: bool
    charges: int
    bonus: int
    distance: int
    visible: bool

    def permits(self, subject):
        if self.distance < 0 or self.charges < 0 or type(self.level) is not int:
            raise ValueError("unknown check context")
        return (
            self.level >= 7
            and self.awake
            and self.reaction
            and self.charges > 0
            and self.bonus >= 1
            and (self.actor == subject or self.distance <= 30 and self.visible)
        )


def options(subject, windows, *, failed):
    if type(failed) is not bool:
        raise ValueError("need a failed check")
    if not failed:
        return ()
    found = {}
    for item in windows:
        if item.actor in found:
            raise ValueError("duplicate contributor")
        found[item.actor] = item
    return tuple(x for x in found.values() if x.permits(subject))


def pay(subject, choices):
    """Choose one supplier, consume their reaction and one use even if the result still fails."""
    if not choices:
        return None
    chosen = min(choices, key=lambda w: (-w.charges, -w.bonus, w.distance, w.actor))
    if not chosen.permits(subject):
        raise ValueError("invalid offer")
    return chosen, replace(chosen, charges=chosen.charges - 1, reaction=False)


def settle(actor, before, after):
    """For a mutable scene, require the live balance and bind the transaction once."""
    if actor.i != before.actor or (actor.stock["flash"], actor.react) != (
        before.charges,
        before.reaction,
    ):
        raise ValueError("not the active budget")
    if (
        not before.reaction
        or before.charges <= 0
        or after != replace(before, charges=before.charges - 1, reaction=False)
    ):
        raise ValueError("not this payment")
    actor.debit("flash")
    actor.react = False
    if (actor.stock["flash"], actor.react) != (after.charges, after.reaction):
        raise ValueError("missing payment")
