"""Fixed defensive formation, no speculative knowledge of death, HP or later initiative."""

from .chain_catalog import require
from .militia_hands import HEAL as WORD
from .militia_hands import MASS
from .trail_cards import CURE, HEAL, MISSILE, SPARE


class Relief:
    def __init__(self, turns, kit, line):
        self.t = turns
        self.kit = kit
        self.line = line
        self.arrows = [20 if c.hand.cls in ("Guide", "Ref") else 0 for c in turns.cards]
        self.arrows_used = self.shots_hit = self.heals = self.empty = 0
        self.stabilized = self.main_used = self.shouts = 0
        self.spells = []
        self.attempted = 0
        self.fired = 0

    def help(self, i, remaining, frame):
        """One paid rescue at most per caster in this response. Get party members up first."""
        t = self.t
        x = self.line
        k = self.kit[i]
        p = t.people[i]
        # No disclosure of a creature's actual death at range. An ally may
        # attempt aid once for an unmoving casualty. Losing the slot is real.
        fallen = [
            j
            for j in range(3)
            if not x.hp[j]
            and frame["distances"][i][7 + j] <= 60
            and not self.attempted >> j & 1
            and not (x.mode.death_known and x.dead >> j & 1)
        ]
        if not x.mode.heal or not fallen:
            n = len(t.ops)
            t.act(i, remaining)
            return "bonus" if len(t.ops) > n else None

        def deliver(targets, name, amount, action):
            self.spells.append((i, name))
            self.main_used += action == "main"
            for j in targets:
                if name != SPARE:
                    self.attempted |= 1 << j
                if x.dead >> j & 1:
                    self.empty += 1
                    x.event("invalid", i, j, name)
                elif name == SPARE:
                    x.stable |= 1 << j
                    x.passed[j] = x.fails[j] = 0
                    self.stabilized += 1
                    x.event("stable", i, j)
                else:
                    x.recovery(j, max(1, amount), name)
                    self.heals += 1
            return action

        # On this formation the entire militia fits in one 30-foot sphere.
        # Use a visible wounded creature as the fixed point of origin.
        group = [j for j, member in enumerate(t.people) if not member.hp]
        wanted = sorted(group, key=lambda j: t.priority(j, remaining))

        def many(rank):
            n = max(1, t.dice.damage(f"mass/{i}", rank - 1, 4) + k.aid.mass)
            for j in wanted:
                t.recover(i, j, n, MASS)
            return deliver(fallen[: 6 - len(wanted)], MASS, n, "bonus")

        if (
            (len(fallen) + len(group) > 1 or k.aid.heal is None)
            and k.aid.mass is not None
            and (rank := t.spell(i, MASS, 3))
        ):
            return many(rank)
        if group and not x.mode.troop_first:
            n = len(t.ops)
            t.act(i, remaining)
            if len(t.ops) > n:
                return "bonus"
        if len(fallen) > 1 and CURE in dict(k.spells) and p.spend(CURE, 5):
            rank = p.uses[-1][1]
            return deliver(
                fallen, CURE, t.dice.damage(f"road/cure/{i}", rank, 8) + dict(k.spells)[CURE], "main"
            )
        for j in fallen:
            if k.aid.heal is not None and (rank := t.spell(i, WORD, 1)):
                return deliver(
                    [j], WORD, t.dice.damage(f"road/word/{i}/{j}", 2 * rank, 4) + k.aid.heal, "bonus"
                )
            if k.aid.mass is not None and (rank := t.spell(i, MASS, 3)):
                return many(rank)
            if CURE in dict(k.spells) and p.spend(CURE, 5):
                rank = p.uses[-1][1]
                return deliver(
                    fallen, CURE, t.dice.damage(f"road/cure/{i}", rank, 8) + dict(k.spells)[CURE], "main"
                )
            if p.spend(HEAL, 6):
                return deliver([j], HEAL, 70 + 10 * (p.uses[-1][1] - 6), "main")
            if p.h.knows(SPARE) and not x.stable >> j & 1:
                return deliver([j], SPARE, 0, "main")
        n = len(t.ops)
        t.act(i, remaining)
        return "bonus" if len(t.ops) > n else None

    def act(self, i, remaining, frame):
        p = self.t.people[i]
        before = len(p.uses)
        spent = self.help(i, remaining, frame)
        if spent == "main":
            return
        # The explicit response is an open challenge, with one real
        # supporting shot where the standing control kit supplies a bow.
        x = self.line
        if self.arrows[i] and p.h.cls in ("Guide", "Ref"):
            self.arrows[i] -= 1
            self.arrows_used += 1
            self.fired |= 1 << i
            d = frame["distances"][i]
            require(d[4] <= 80, "shortbow range")
            key = f"road/bow/{i}"
            roll = self.t.dice.d(key + "/hit")
            if p.prone or any(
                d[4 + j] <= 5 and (j == 0 or not x.enemy_frozen >> (j - 1) & 1) for j in range(3)
            ):
                roll = min(roll, self.t.dice.d(key + "/other"))
            if roll == 20 or roll != 1 and roll + p.h.dex >= 17 + 2 * frame["cover"][i][4]:
                self.shots_hit += 1
                x.enemy_damage(0, self.t.dice.damage(key + "/damage", 1 + (roll == 20), 6) + p.h.dex, "bow")
            x.event("arrow", i, roll)
        elif len(p.uses) == before and p.spend(MISSILE, 1):
            # One die per missile here. Do not use the same slot again to heal.
            n = p.uses[-1][1] + 2
            x.enemy_damage(0, self.t.dice.damage(f"road/missile/{i}", n, 4) + n, "missile")
            self.spells.append((i, MISSILE))
        else:
            self.shouts += 1
            x.event("public-warning", i)
        require(len(p.uses) - before <= 1, "two slots on this turn")
