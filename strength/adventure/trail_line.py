"""First-round militia actions, before and after a party becomes a visible threat."""

from dataclasses import dataclass, field

from .chain_catalog import require
from .pyarados import TRAIL, trail


@dataclass
class Arrival:
    """Voluntary waiting and elapsed time are independent, even across lost turns."""

    offer: tuple | None = None
    exposed: tuple | None = None
    skipped: int = 0
    lost: int = 0
    passed_by: set = field(default_factory=set)
    redirected: list = field(default_factory=list)
    rounds: int = 0

    def seen(self, seat=None):
        if self.exposed is None:
            self.exposed = (self.rounds, seat)

    def turn(self, seat, *, available, commit):
        require(0 <= seat < 4 and not (commit and not available), "impossible intervention")
        if self.exposed is not None:
            return
        if not available:
            self.lost += 1
            return
        if self.offer is None:
            self.offer = (self.rounds, seat)
        if commit:
            self.seen(seat)
        else:
            self.skipped += 1
            self.passed_by.add(seat)

    def divert(self, who):
        require(self.exposed is not None and who not in self.redirected, "unknown or duplicate target switch")
        self.redirected.append(who)

    @property
    def prompt(self):
        return self.exposed is not None and not self.skipped

    @property
    def personal_prompt(self):
        # Public commitment need not have a single individual acting first.
        if self.exposed is None or self.exposed[1] is None:
            return None
        return self.exposed[1] not in self.passed_by

    def finish(self, defenders):
        self.rounds += 1
        if self.exposed is None:
            for j, name in enumerate(TRAIL):
                hp = trail(self.rounds, joined=False)[name]
                if hp == 0:
                    defenders.kill(j)


@dataclass(frozen=True)
class Conditions:
    approach: str = "quiet"
    saves: bool = False
    risk: bool = False
    heal: bool = True
    guard: bool = True
    lead: str = "spell"
    allies: bool = True
    ties: bool = True
    relay: bool = True
    visible: int = 15
    stunned: tuple = ()
    death_known: bool = False
    troop_first: bool = False

    def __post_init__(self):
        require(
            self.approach in ("open", "quiet", "guide", "watch") and self.lead in ("spell", "pummel"),
            "bad plan",
        )
        require(
            all(
                type(v) is bool
                for v in (
                    self.saves,
                    self.risk,
                    self.heal,
                    self.guard,
                    self.allies,
                    self.ties,
                    self.relay,
                    self.death_known,
                    self.troop_first,
                )
            )
            and type(self.visible) is int
            and 0 <= self.visible < 16
            and len(set(self.stunned)) == len(self.stunned)
            and all(type(x) is int and 0 <= x < 4 for x in self.stunned),
            "bad setting",
        )


class Defenders:
    def __init__(self, mode, dice, debug=False):
        self.mode, self.dice = mode, dice
        start = trail(0, joined=True)
        self.hp = [start[k] for k in TRAIL]
        self.monsters = [209, 189, 189]
        self.parry = [True, True, True]
        self.ac = [17, 17, 16]
        self.dead = self.fallen = self.frozen = self.stable = self.healed = self.saved = self.did = 0
        self.enemy_frozen = 0
        self.prone = 0
        self.fails = [0] * 3
        self.passed = [0] * 3
        self.foe_react = True
        self.grip = [set(), set()]
        self.parries = self.blocks = self.damage = self.friendly = self.claws = self.pincers = (
            self.punches
        ) = 0
        self.oa = self.natural = self.troop_strikes = self.turned = self.risk_used = 0
        self.log = [] if debug else None
        self.before = None
        self.rejoined = 0
        self.aura = [0, 0, 0]

    def event(self, *args):
        if self.log is not None:
            self.log.append(args)

    def alive(self, j):
        return self.hp[j] > 0

    def active(self, j):
        return self.alive(j) and not self.frozen >> j & 1

    def kill(self, j):
        self.hp[j] = 0
        self.dead |= 1 << j
        self.fallen |= 1 << j
        self.stable &= ~(1 << j)

    def hurt(self, j, amount):
        p = self.hp[j]
        require(p > 0 and amount >= 0, "no deliberate execution in this window")
        self.hp[j] = max(0, p - amount)
        self.damage += min(p, amount)
        if not self.hp[j]:
            self.fallen |= 1 << j
            self.prone |= 1 << j
            if not self.mode.saves or amount - p >= (65, 65, 45)[j]:
                self.kill(j)

    def recovery(self, j, amount, source):
        require(not self.dead >> j & 1 and amount > 0, "dead or empty healing")
        if not self.hp[j]:
            self.stable &= ~(1 << j)
            self.passed[j] = self.fails[j] = 0
            if source == "death20":
                self.natural += 1
            else:
                self.saved |= 1 << j
        self.hp[j] = min((65, 65, 45)[j], self.hp[j] + amount)
        if source != "death20":
            self.healed |= 1 << j
        self.event("heal", j, amount, source)

    def death(self, j):
        if self.dead >> j & 1 or self.stable >> j & 1:
            return
        r = self.dice.d(f"road/death/{j}")
        if r == 20:
            self.recovery(j, 1, "death20")
        elif r != 1 and r + self.aura[j] >= 10:
            self.passed[j] += 1
        else:
            self.fails[j] += 2 if r == 1 else 1
        if self.fails[j] >= 3:
            self.kill(j)
        elif self.passed[j] >= 3:
            self.stable |= 1 << j
            self.passed[j] = self.fails[j] = 0

    def snapshot(self):
        if self.before is None:
            self.before = tuple(self.hp)

    def strike(self, m, j, board, key):
        """Monster m uses one natural weapon. Apply an NPC reaction on the hit."""
        d = board["distances"][4 + m][7 + j]
        require(d <= 10 and self.alive(j), "invalid melee")
        paralyzed = bool(self.frozen >> j & 1)
        prone = bool(self.prone >> j & 1)
        r = self.dice.d(key + "/hit")
        if (paralyzed or prone and d <= 5) and not (prone and d > 5):
            r = max(r, self.dice.d(key + "/advantage"))
        elif prone and d > 5 and not paralyzed:
            r = min(r, self.dice.d(key + "/disadvantage"))
        ac = self.ac[j] + 2 * board["cover"][4 + m][7 + j]
        total = r + (9 if m else 11)
        self.event("aim", m, j, d)
        if r == 1 or r != 20 and total < ac:
            return False
        if j != 2 and self.mode.guard and self.parry[j] and self.active(j):
            self.parry[j] = False
            self.parries += 1
            if r != 20 and total < ac + 2:
                self.blocks += 1
                return False
        crit = r == 20 or paralyzed and d <= 5
        n, f, flat = (2, 10, 5) if m else (3, 8, 6)
        damage = self.dice.damage(key + "/damage", n * (1 + int(crit)), f) + flat
        self.hurt(j, damage)
        self.event("damage", m, j, damage, self.hp[j])
        if m and j < 2:
            self.grip[m - 1].add(j)
        return True

    def focus(self, who, board, priority):
        choices = []
        for j in range(3):
            if not self.alive(j):
                continue
            d = board["distances"][4 + who][7 + j]
            if d > 10:
                continue
            rigid = bool(self.frozen & self.mode.visible & (1 << j))
            choices.append(
                (rigid and d <= 5, rigid, j == priority, d <= 5, not board["cover"][4 + who][7 + j], -d, -j)
            )
        return -max(choices)[-1] if choices else None

    def dancer(self, board):
        require(not self.turned & 1, "dancer already acted")
        self.turned |= 1
        self.foe_react = True
        if self.mode.risk:
            self.risk_used = 1
            for j, save in enumerate((0, 0, 1)):
                if (
                    board["distances"][4][7 + j] <= 20
                    and not self.dead >> j & 1
                    and self.dice.d(f"road/dance/{j}") + save < 18
                ):
                    self.frozen |= 1 << j
            for i in range(2):
                if board["distances"][4][5 + i] <= 20 and self.dice.d("friend/" + str(i)) + 7 < 18:
                    self.enemy_frozen |= 1 << i
                    self.friendly += 1
        focus = 0
        for n in range(4 if self.mode.risk else 1):
            focus = self.focus(0, board, focus)
            if focus is None:
                break
            self.claws += 1
            self.strike(0, focus, board, f"claw/{n}")

    def pair(self, board):
        require(not self.turned & 6, "pair already acted")
        self.turned |= 6
        for i in range(2):
            if self.enemy_frozen >> i & 1:
                if self.dice.d(f"again/fiend/{i}") + 7 >= 18:
                    self.enemy_frozen &= ~(1 << i)
                continue
            focus = 1
            for n in (0, 1):
                focus = self.focus(i + 1, board, focus)
                if focus is None:
                    break
                self.pincers += 1
                self.strike(i + 1, focus, board, f"pincer/{i}/{n}")
            valid = [j for j in self.grip[i] if self.alive(j)]
            if valid:
                j = min(valid, key=lambda k: (k != 1, k))
                amount = self.dice.damage(f"pummel/{i}", 3, 6) + 5
                if (
                    self.active(j)
                    and self.dice.d(f"road/pummel-save/{i}/{j}") + 1 + 2 * board["cover"][5 + i][7 + j] >= 17
                ):
                    amount //= 2
                self.punches += 1
                self.hurt(j, amount)
                self.event("pummel", i, j, amount, self.hp[j])

    def melee(self, j, m, board, key):
        d = board["distances"][7 + j][4 + m]
        require(d <= (10 if j == 2 else 5) and self.active(j), "invalid allied strike")
        roll = self.dice.d(key + "/hit")
        rigid = m != 0 and bool(self.enemy_frozen >> (m - 1) & 1)
        hindered = bool(self.prone >> j & 1) or any(
            j in group and i + 1 != m for i, group in enumerate(self.grip)
        )
        if rigid != hindered:
            roll = (max if rigid else min)(roll, self.dice.d(key + "/other"))
        ac = 17 + 2 * board["cover"][7 + j][4 + m]
        score = roll + (6 if j == 2 else 5)
        self.troop_strikes += 1
        if roll == 1 or roll != 20 and score < ac:
            return
        if m == 0 and self.foe_react:
            self.foe_react = False
            if score < ac + 5 and roll != 20:
                return
        crit = roll == 20 or rigid and d <= 5
        n, f, flat = (1, 10, 4) if j == 2 else (2, 6, 3)
        self.enemy_damage(m, self.dice.damage(key + "/damage", n * (1 + int(crit)), f) + flat, "militia")

    def enemy_damage(self, m, amount, kind):
        self.monsters[m] -= amount
        require(self.monsters[m] > 0, "enemy died: resolve target and remaining actions")
        self.event(kind, m, amount)

    def exit(self, group, board):
        if not self.mode.allies:
            return
        for j in (0, 1, 2):
            if not self.parry[j] or not self.active(j):
                continue
            for m in group:
                if board["distances"][7 + j][4 + m] <= (10 if j == 2 else 5):
                    self.parry[j] = False
                    self.oa += 1
                    self.melee(j, m, board, f"road/opportunity/{m}/{j}")
                    break

    def turn(self, j, board):
        if self.dead >> j & 1:
            return
        self.parry[j] = True
        if not self.hp[j]:
            self.death(j)
        if self.active(j):
            self.did |= 1 << j
            self.rejoined |= self.saved & 1 << j
            if not any(j in v for v in self.grip):
                self.prone &= ~(1 << j)
            if self.mode.allies:
                for m in (2, 1, 0) if j == 2 else (0, 1, 2):
                    if board["distances"][7 + j][4 + m] <= (10 if j == 2 else 5):
                        for n in range(2):
                            self.melee(j, m, board, f"road/ally/{j}/{n}")
                        break
        if (
            self.frozen >> j & 1
            and not self.dead >> j & 1
            and self.dice.d(f"road/again/{j}") + (j == 2) + self.aura[j] >= 18
        ):
            self.frozen &= ~(1 << j)
