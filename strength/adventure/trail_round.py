"""Actual order through everyone's first turn. The intervention trigger never heals a casualty."""

from dataclasses import replace
from types import SimpleNamespace

from .abveku import Encounter, Plan
from .chain_catalog import require
from .militia_aid import Response, Triage
from .militia_pressure import advance
from .militia_saves import reserve
from .trail_cards import Supply
from .trail_line import Arrival, Conditions, Defenders
from .trail_rescue import Relief


def initiative(kit, dice, rule):
    entries = []
    for j, c in enumerate(kit):
        r = dice.d(f"initiative/{j}")
        if c.advantage:
            r = max(r, dice.d(f"road/advantage/{j}"))
        entries.append((-(r + c.aid.hand.dex + c.boost), int(rule.ties), j))
    # Each type of NPC rolls together. In these controls both enemy
    # groups win ties with other NPCs, Yaris goes before Tilda.
    for k, bonus in ((4, 11), (5, 6), (6, 3), (7, 2)):
        entries.append((-(dice.d(f"initiative/{k}") + bonus), int(not rule.ties), k))
    return tuple(k for _, _, k in sorted(entries))


def assemble(group):
    a, g, v, b = group
    return a, Supply(g), Supply(v), b


class Field:
    def __init__(self, layout, frames):
        self.frames = frames
        self.layout = layout["packed-distant"]
        self.variants = {}

    def scene(self, signal):
        if signal not in self.variants:
            self.variants[signal] = Encounter(self.layout, Plan(signal=signal))
        return self.variants[signal]


class Round:
    def __init__(self, field, kit, dice, mode, *, order=None, debug=False):
        self.mode = mode
        self.kit = kit
        self.cards = tuple(c.apply() for c in kit)
        self.hands = tuple(x.hand for x in self.cards)
        self.order = order if order is not None else initiative(kit, dice, mode)
        require(tuple(sorted(self.order)) == tuple(range(8)), "missing or duplicate turn")
        self.dice = dice
        self.arrive = Arrival()
        self.line = Defenders(mode, dice, debug)
        self.frames = field.frames
        self.flags = 0
        self.scene = field.scene(mode.visible)
        self.state = self.scene.start(self.hands)
        self.state.reserve = reserve(self.cards, "normal")
        self.turns = Triage(
            self.state,
            self.cards,
            self.scene.board,
            dice,
            Response(order=tuple(j for j in self.order if j < 4)),
        )
        self.relief = Relief(self.turns, kit, self.line)
        self.state.stunned = self.turns.stunned = sum(1 << i for i in mode.stunned)
        self.pressure = None

        self.line_act = 0
        self.up = 0
        if mode.approach == "open":
            self.arrive.seen()
            self.record()

    @property
    def board(self):
        return self.frames[self.flags]

    def record(self):
        self.line.snapshot()
        self.line_act = self.line.turned
        self.line.event("recognized", self.arrive.exposed, self.line.before)

    def player(self, i):
        ready = self.turns.begin(i)
        hidden = self.arrive.exposed is None
        commit = ready and (self.mode.approach == "quiet" or self.mode.approach == "guide" and i == 2)
        self.arrive.turn(i, available=ready, commit=commit)
        if ready:
            if hidden and commit:
                self.record()
            if self.arrive.exposed is not None:
                self.up |= 1 << i
                remaining = self.order[self.order.index(i) + 1 :]
                self.relief.act(i, remaining, self.board)
        self.turns.end(i)
        self.state.stunned = self.turns.stunned

    def dancer(self):
        line = self.line
        if self.arrive.exposed is None:
            line.dancer(self.board)
            return
        self.arrive.divert(4)
        line.foe_react = True
        line.exit((0,), self.board)
        self.flags |= 1
        line.turned |= 1
        # Everyone else is still at least 40 feet from the charge endpoint.
        self.scene.run(self.hands, self.dice, started=self.state)
        require(not self.state.exposed, "unpriced friend inside the party dance")
        line.event("claws", tuple(a.target for a in self.state.attacks))

    def pair(self):
        line = self.line
        if self.arrive.exposed is None:
            line.pair(self.board)
            return
        hold = not line.turned & 1
        line.turned |= 6
        self.state.friends = line.enemy_frozen
        start = self.scene.board
        out = {}
        route = []
        for i in range(2):
            m = i + 1
            if not line.enemy_frozen >> i & 1:
                self.arrive.divert(5 + i)
                if not hold:
                    line.exit((m,), self.board)
                    self.flags |= 2 << i
            t = 4 + m
            route.append({"reach": self.board["distances"][t][:4], "cover": self.board["cover"][t][:4]})
        out["hold" if hold else "follow"] = route
        proxy = SimpleNamespace(board={**start, **out}, config=self.scene.config)
        pressure = advance(
            proxy,
            self.cards,
            self.state,
            self.dice,
            hold=hold,
            allow_counter=True,
            prefer_spell=self.mode.lead == "spell",
            coordinate=self.mode.relay,
        )
        line.enemy_frozen = self.state.friends
        self.turns.stunned = self.state.stunned = self.state.stunned | pressure.stunned
        self.pressure = pressure
        line.event("redirect", hold, pressure.casts, len(pressure.strikes))

    def play(self):
        for x in self.order:
            if x < 4:
                self.player(x)
            elif x == 4:
                self.dancer()
            elif x == 5:
                self.pair()
            elif x == 6:
                self.line.turn(0, self.board)
                self.line.turn(1, self.board)
            else:
                self.line.turn(2, self.board)
        self.arrive.finish(self.line)
        return self.result()

    def result(self):
        m = self.line
        a = self.arrive
        s = self.state
        q = self.relief
        r = self.pressure
        before = m.before if m.before is not None else tuple(m.hp)
        active = sum(m.active(j) for j in range(3))
        alive = 3 - m.dead.bit_count()
        standing = sum(hp > 0 for hp in m.hp)
        used = sum(len(p.uses) for p in s.people)
        for p in s.people:
            require(p.pact + sum(p.slots) + len(p.uses) == p.h.pact + sum(p.h.slots), "slot ledger")
        require(m.turned == 7 and active <= standing <= alive and m.dead & m.saved == 0, "reconcile turn")
        return {
            "recognized": int(a.exposed is not None),
            "prompt": int(a.prompt),
            "delayed": int(a.skipped > 0),
            "blocked": a.lost,
            "passed": a.skipped,
            "groupsBefore": int(bool(self.line_act & 1)) + int(bool(self.line_act & 6)),
            "redirect": int(bool(a.redirected)),
            "redirected": len(a.redirected),
            "beforeZero": before.count(0),
            "anyBefore": int(0 in before),
            "damage": m.damage,
            "falls": m.fallen.bit_count(),
            "veteranA": m.hp[0],
            "veteranB": m.hp[1],
            "centaur": m.hp[2],
            "allUp": int(standing == 3),
            "up": standing,
            "active": active,
            "alive": alive,
            "lost": m.dead.bit_count(),
            "unresolved": alive - standing,
            "stable": m.stable.bit_count(),
            "recovered": m.saved.bit_count(),
            "helpedUp": m.rejoined.bit_count(),
            "natural": m.natural,
            "allAct": int(active == 3),
            "soldierTurns": m.did.bit_count(),
            "parry": m.parries,
            "blockedHits": m.blocks,
            "opportunity": m.oa,
            "troopStrikes": m.troop_strikes,
            "atVeterans": m.claws + m.pincers,
            "pummel": m.punches,
            "friendly": m.friendly,
            "noPartyTurn": int(not self.up),
            "acting": self.up.bit_count(),
            "ownTurn": self.up & 1,
            "othersTurn": (self.up & 14).bit_count(),
            "partyDown": s.down().bit_count(),
            "ownDown": s.down() & 1,
            "othersDown": (s.down() & 14).bit_count(),
            "partyReady": 4 - self.turns.disabled().bit_count(),
            "atParty": len(s.attacks) + (len(r.strikes) if r else 0),
            "stuns": r.casts if r else 0,
            "counter": r.attempts if r else 0,
            "slots": used,
            "wasted": q.empty,
            "bows": q.arrows_used,
            "bowHits": q.shots_hit,
            "signals": q.shouts,
            "crewGotUp": self.turns.revived.bit_count(),
            "rescues": q.heals,
            "flash": sum(x[0] == "flash" for x in s.reserve.events) if s.reserve else 0,
            "rerolls": sum(x[0] == "reroll" for x in s.reserve.events) if s.reserve else 0,
            "pool": sum(c.pool - u for c, u in zip(self.cards, self.turns.lay, strict=True)),
            "origin": sum(c.initiate and not u for c, u in zip(self.cards, self.turns.initiate, strict=True)),
            "soul": r.soul_cost if r else 0,
            "freeCounter": r.free_casts if r else 0,
            "healingSlots": sum(name not in ("Spare the Dying", "Magic Missile") for _, name in q.spells),
            "massHeal": sum(name in ("Mass Healing Word", "Mass Cure Wounds") for _, name in q.spells),
            "spare": sum(name == "Spare the Dying" for _, name in q.spells),
            "castHeal": sum(name == "Heal" for _, name in q.spells),
            "arrowsLeft": q.arrows[2],
            "partyHealing": len(self.turns.ops),
            "missiles": sum(spell == "Magic Missile" for _, spell in q.spells),
            "crewAndMilitia": int(standing == 3 and not s.down()),
        }


def scenario():
    base = Conditions()
    street = replace(base, approach="open")
    test = replace(base, saves=True)
    return {
        "open": street,
        "openSaves": replace(street, saves=True),
        "quiet": base,
        "quietSaves": test,
        "knownDead": replace(base, death_known=True),
        "troopFirst": replace(test, troop_first=True),
        "quietNoAid": replace(test, heal=False),
        "guide": replace(base, approach="guide"),
        "guideSaves": replace(test, approach="guide"),
        "noParry": replace(base, guard=False),
        "risk": replace(base, risk=True),
        "riskSaves": replace(test, risk=True),
        "pummel": replace(base, lead="pummel"),
        "openPummel": replace(street, lead="pummel"),
        "noRead": replace(base, visible=0),
        "tie": replace(base, ties=False),
        "noRelay": replace(base, relay=False),
    }
