"""The Stunned save is not a death save. Neither check grants an action."""

from contextlib import contextmanager
from unittest.mock import patch

from .chain_catalog import require
from .fort_encounter import Encounter

END = Encounter.turn_end


def affected(p):
    return p.active and not p.life.dead and p.stun and p.stun[0] == "word"


def constitution(g, p, tick, key):
    # The incapacitated target does not request an elective expenditure.
    # Only the ordinary save, a present aura and an active Bless apply.
    dc = p.stun[2]

    def draw(sides=20, tail=""):
        if g.tick == tick:
            return g.roll(key + tail, sides)
        return g.dice.d(f"fort/{tick - g.start}/{p.i}/{key}{tail}", sides)

    die = draw()
    aura = max((q.aura for q in g.party if q.awake and g.dist(q, p) <= 10 and g.sight(q, p)), default=0)
    mod = p.saves[2] - p.aura + aura
    if g.blessing(p) and tick < g.party[p.blessed].focus[3]:
        mod += draw(4, "/bless")
    if die + mod >= dc:
        p.stun = None
    return [tick, p.i, die, mod, dc, int(p.stun is None)]


def quiet(g, events):
    """Advance outstanding saves on the same timeline before the first possible natural wake."""
    checked = []
    if g.soldiers[0].dead or g.departed_ids:
        return checked
    waiting = [p for p in g.party[:4] if affected(p)]
    if not waiting:
        return checked
    # Do not skip the action of an alert delegate. Only advance a vigil
    # that the episode actually needs, with an explicit lower bound.
    start = g.tick
    if g.soldiers[0].hp and any(p.awake for p in g.party[:4]):
        return checked
    bound = min((s + 600 for s, _, _ in events.values()), default=start)

    for t in range(start + 1, bound):
        for p in waiting:
            if affected(p):
                require(p.i in events and not p.hp, "awake participant needs a full turn")
                checked.append(constitution(g, p, t, "stun-end"))
        if all(not affected(p) for p in waiting):
            break
    require(not any(affected(p) for p in waiting), "stun may outlast recovery")
    return checked


@contextmanager
def combat():
    records = []

    def step(g, p):
        if hasattr(g, "courier") and p.card and not p.hp and affected(p):
            records.append(constitution(g, p, g.tick, "stun-end"))
        return END(g, p)

    with patch.object(Encounter, "turn_end", step):
        yield records
