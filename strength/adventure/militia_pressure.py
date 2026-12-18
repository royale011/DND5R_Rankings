"""Two following Glabrezu turns. Control: both close before the party acts again."""

from dataclasses import dataclass, field

from .abveku import roll_attack
from .chain_catalog import require
from .enemy_decisions import observe
from .militia_hands import COUNTER


@dataclass
class Pressure:
    stunned: int = 0
    grabbed: list = field(default_factory=list)
    casts: int = 0
    skipped: int = 0
    attempts: int = 0
    blocked: int = 0
    punches: int = 0
    slowed: int = 0
    counters: set = field(default_factory=set)
    called: set = field(default_factory=set)
    soul_cost: int = 0
    free_casts: int = 0
    strikes: list = field(default_factory=list)


def resist(party, state, wing, policy, dice, index, spent):
    """Attempt to interrupt perceived hostile spellcasting before its result is known."""
    if not policy:
        return False
    for j, c in enumerate(party):
        p = state.people[j]
        if (
            c.counter is None
            or wing["reach"][j] > 60
            or not p.hp
            or (state.frozen | spent.stunned) >> j & 1
            or not p.reaction
            or j in spent.counters
        ):
            continue
        # No precharged Rage or soul fragments in the depleted control.
        if c.price == "rage":
            continue
        if c.price == "fragments" and c.fragments < 2:
            continue
        if c.price == "slot":
            if not p.spend(COUNTER, 3, reaction=True):
                continue
        else:
            require(c.price in ("leyline", "fragments"), "unbound spell source")
            p.reaction = False
        if c.price == "fragments":
            spent.soul_cost += 2
        if c.price == "leyline":
            spent.free_casts += 1
        spent.counters.add(j)
        spent.attempts += 1
        # Counterspell is a spell, so Magic Resistance applies even when the
        # preceding dance did not qualify. +9 on the fiend's Constitution save.
        stopped = max(dice.d(f"counter/{index}/{a}") for a in (1, 2)) + 9 < 13 + c.counter
        spent.blocked += stopped
        return stopped
    return False


def intent(wing, signs, positions, *, spell=False, focus=None, called=()):
    """Recognizable restraint, visible threat and reach only. No HP threshold test."""
    choices = []
    for j, d in enumerate(wing["reach"]):
        if not signs.visible >> j & 1 or signs.fallen >> j & 1 or d > (60 if spell else 10):
            continue
        immobile = bool(signs.stopped >> j & 1)
        if spell:
            if immobile:
                continue
            rank = (j not in called, bool(signs.threatening >> j & 1), -d)
        else:
            rank = (
                immobile and d <= 5,
                immobile,
                focus == j,
                d <= 5,
                not wing["cover"][j],
                bool(signs.threatening >> j & 1),
                -d,
            )
        x, y, _ = positions[j]
        choices.append((rank, x, -abs(y), y, j))
    return max(choices)[-1] if choices else None


def advance(
    scene,
    party,
    state,
    dice,
    *,
    allow_counter=True,
    prefer_spell=False,
    hold=False,
    budget=2,
    coordinate=True,
):
    """No free re-aiming of the attacker's previous conditions or extra actions."""
    board, policy = scene.board, scene.config
    require(board["positions"][state.point]["to"] == [5, 0, 0], "need another path for this landing")
    require(budget in (0, 1, 2), "invalid spell budget")
    used = Pressure()

    def signs():
        return observe(
            sight=policy.visible,
            moving=policy.signal,
            freeze=state.frozen,
            down=state.down(),
            threats=1 << 2,
        )

    for i, wing in enumerate(board["hold"] if hold else board["follow"]):
        if state.friends >> i & 1:
            # Repeating the save only at turn end cannot refund the lost attack.
            used.skipped += 1
            roll = dice.d(f"again/fiend/{i}")
            if policy.magic:
                roll = max(roll, dice.d(f"again/fiend/{i}/mr"))
            if roll + 7 >= 18:
                state.friends &= ~(1 << i)
            continue
        own = []
        focus = None
        for j in () if hold else (0, 1):
            focus = intent(wing, signs(), board["team"], focus=focus)
            if focus is None:
                break
            target = state.people[focus]
            hit, _, damage = roll_attack(
                target,
                disabled=bool((state.frozen | used.stunned) >> focus & 1),
                paralyzed=bool(state.frozen >> focus & 1),
                adjacent=wing["reach"][focus] <= 5,
                covered=policy.cover and wing["cover"][focus],
                config=policy,
                dice=dice,
                key=f"pincer/{i}/{j}",
                bonus=9,
                count=2,
                faces=10,
                flat=5,
            )
            used.strikes.append((i, focus, damage))
            if hit and target.hp and focus not in own:
                own.append(focus)
                used.grabbed.append((i, focus))
        valid = [j for j in own if state.people[j].hp]
        caster_target = intent(wing, signs(), board["team"], spell=True, called=used.called)
        # A second attacker can use its grapple or conserve the daily use.
        if caster_target in used.called:
            caster_target = None
        if caster_target is not None and used.casts < budget and (prefer_spell or not valid):
            # Announce the chosen opponent, never their numerical HP, save or spell result.
            if coordinate and not state.friends:
                used.called.add(caster_target)
            used.casts += 1
            if resist(party, state, wing, allow_counter, dice, i, used):
                continue
            # The controller never reads HP. Apply the threshold after committing.
            if state.people[caster_target].hp <= 150:
                used.stunned |= 1 << caster_target
            else:
                used.slowed |= 1 << caster_target
            continue
        if valid:
            # One Pummel on its own grapple, never a second target belonging to its ally.
            victim = valid[0]
            p = state.people[victim]
            amount = dice.damage(f"pummel/{i}", 3, 6) + 5
            if not (state.frozen | used.stunned) >> victim & 1:
                disabled = state.down() | state.frozen | used.stunned
                aura = max(
                    (
                        u.h.aura
                        for n, u in enumerate(state.people)
                        if not disabled >> n & 1 and board["links"][victim][n] <= 10
                    ),
                    default=0,
                )
                if dice.d(f"dex/{i}/{victim}") + p.h.entry.seat.dex_save - p.h.aura + aura >= 17:
                    amount = 0 if p.h.evasion else amount // 2
                elif p.h.evasion:
                    amount //= 2
            p.harm(amount)
            used.punches += 1
    return used
