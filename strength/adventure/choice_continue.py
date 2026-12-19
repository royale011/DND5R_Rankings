"""Resume the same clear L27 when someone is stable or dead.

The operation is voluntary in the attrition control. It never converts
a casualty into another participant, slot, or successful evacuation.
"""

import json
import sys
from collections import Counter
from pathlib import Path

from . import choice_giant as full
from . import choice_people as teams
from .burden_sheets import kit
from .chain_catalog import require
from .choice_climb import LUGGAGE
from .fort_map import shortest
from .landro import Engine, act
from .landro_return import Opening, tie
from .station_trials import dispatch

FIELDS = (
    "wait",
    "hoursWaited",
    "resumeFour",
    "short",
    "reassigned",
    "shortHanded",
    "diedBefore",
    "leftBehind",
    "noHands",
    "noStores",
    "stillDying",
    "missingPack",
)


def redistribute(party):
    # No item can be left in the inventory of someone who is not coming.
    live = [p.i for p in party if p.awake]
    if not live:
        return None
    remaining = {
        i: kit(party[i].name, 13)["normal100"] - kit(party[i].name, 13)["load100"] - 400 for i in live
    }
    seats = [None] * len(LUGGAGE)
    for index in [0, 1, 2, *range(3, 19), *range(19, 27)]:
        if index >= 3:
            owner = (index - (19 if index >= 19 else 3)) % 4
            if owner not in live:
                continue
        else:
            owner = max(live, key=lambda i: remaining[i])
        if remaining[owner] < LUGGAGE[index]:
            owner = max(live, key=lambda i: remaining[i])
        if remaining[owner] < LUGGAGE[index]:
            return None
        seats[index] = owner
        remaining[owner] -= LUGGAGE[index]
    return tuple(seats)


class Remainder(full.Journey):
    absent = frozenset()

    def can_read(self, p):
        return (
            p.awake
            and "Teleport" in p.available
            and p.slot(7)
            and all(q.i in self.absent or self.sight(p, q, 10) for q in self.party)
        )

    def release_piece(self):
        if not self.absent:
            return super().release_piece()
        # Cost-bearing actions are restricted to those still present.
        ready = [p for p in self.party if p.i not in self.absent and p.awake]
        require(ready and len(ready) + len(self.absent) == 4, "unidentified survivor")
        self.knot, time = tie(ready, 85, Opening(), self.rng)
        self.tick += time
        priority = sorted(ready, key=lambda p: (-(p.saves[4] - p.aura + self.aura(p)), -p.hp))
        # They regroup and transfer both ordinary gear and the key
        # before anyone touches the engine.
        self.second = priority[0].i
        self.tick += 2
        for p in ready:
            if not p.stock["inspire"]:
                continue
            q = next((h for h in priority if h is not p and not h.inspired and self.sight(p, h, 60)), None)
            if q:
                p.debit("inspire")
                q.inspired = (p.i, self.tick + 600)
                self.advance()
        state = Engine()
        casters = [
            p for p in ready if "Dispel Magic" in p.available and p.h.entry.casting is not None and p.slot(3)
        ]
        if casters:
            p = min(casters, key=lambda h: (h.slot(3), -h.h.entry.casting, h.i))
            rank = self.spell(p, "Dispel Magic", 3)
            state, _ = act(
                state, self.tick, "dispel", slot=rank, check=self.roll(f"dispel/{p.i}") + p.h.entry.casting
            )
            self.advance()
        for p in priority:
            if state.suppress_until is not None and self.tick < state.suppress_until:
                state, _ = act(state, self.tick, "touch")
            else:
                ok = self.save(p, 4, 15, f"touch/{p.i}", important=True)
                state, harm = act(
                    state,
                    self.tick,
                    "touch",
                    check=15 if ok else 14,
                    damage=self.rng.dice(f"psychic/{p.i}", 2, 10),
                )
                self.wound(p, harm, f"shock/{p.i}", "psychic")
            if state.held:
                self.holding = p.i
                self.loose = not p.hp
                self.picked = True
                return state
            if not p.hp:
                return None
            self.advance()
        return None

    def start_escape(self):
        if not super().start_escape():
            return False
        self.queue = [i for i in self.queue if i not in self.absent]
        if self.line in self.absent:
            self.line = next(i for i in range(4) if i not in self.absent)
        return True

    def finish_walk(self):
        if self.teleported:
            self.out -= self.absent
            self.steps["left"] = len(self.out)
        super().finish_walk()
        for i in self.absent:
            self.party[i].active = False
        require(not self.absent & self.out, "absent passenger")

    def restart(self, ledger):
        from .choice_battle import MOUTH

        require(self.steps["mouth"] and not self.steps["engine"], "wrong resumption")
        ledger["diedBefore"] = sum(p.life.dead for p in self.party)
        if not any(p.awake or p.life.stable for p in self.party):
            ledger["noHands"] = 1
            return
        if any(p.life.dying for p in self.party):
            ledger["stillDying"] = 1
            return
        wait = 0
        for p in self.party:
            if p.life.stable:
                wait = max(wait, self.rng.number(f"mouth/stable/{p.i}", 4))
                p.life.heal(1)
                ledger["wait"] += 1
        ledger["hoursWaited"] = wait
        self.tick += 600 * wait
        # A stable person's recovery is not a completed rest. End transient
        # bonuses, do not return spent spell slots, Focus or Hit Dice.
        if wait:
            for p in self.party:
                p.inspired = None
        self.absent = frozenset(p.i for p in self.party if p.life.dead)
        active = [p for p in self.party if p.awake]
        if not active or len(active) + len(self.absent) != 4:
            ledger["noHands"] = 1
            return
        if self.absent:
            ledger["short"] = 1
            for i in self.absent:
                p = self.party[i]
                if len(p.pos) == 2 and not any(
                    shortest(self.mode, h.pos, 1, p.pos, 1, 5, limit=120, floor=MOUTH) for h in active
                ):
                    ledger["missingPack"] = 1
                    return
            shares = redistribute(self.party)
            if not shares:
                ledger["noStores"] = 1
                return
            self.bags = shares
            self.second = shares[0]
            ledger["reassigned"] = 1
            self.tick += 12 * len(self.absent)
        self.gather()
        for p in active:
            if p.bolt:
                p.speed += 10
                p.bolt = False
                self.tick += 1
                self.wound(p, self.rng.dice(f"bolt/remove/{p.i}", 2, 4), "extraction", "slashing")
        if not all(p.awake for p in active):
            return
        if not self.absent and not self.care_before("mouth"):
            return
        ledger["shortHanded" if self.absent else "resumeFour"] = 1
        ledger["leftBehind"] = len(self.absent)
        self.steps["engine"] = 1
        self.steps["entrySlots"] = sum(len(p.used) for p in self.party)
        self.tick += 6
        for p, path in zip(self.party, self.shaft, strict=True):
            p.active = p.i not in self.absent
            p.pos = path["start"]
            p.check()
        self.stats.clear()
        self.logbook.clear()
        self.lifted.clear()


def work(args):
    *folders, health, books, first, second, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    jobs, opts, _, cost = teams.load(folders, health, books)
    maps, _ = full.verify_geometry()
    rows = []
    for case in sorted(teams.cases("all") + teams.cases("fresh"))[i::n]:
        seed = case[0]
        d = first
        if not (d / f"{seed}.done").is_file():
            d = second
        s, original = json.loads((d / f"{seed}.done").read_bytes())
        require(seed == s, "other scenario")
        team, hero = teams.crew(case, opts)
        updated = []
        for name, mode, arms in original:
            r = dict(zip(full.METRICS, arms[0], strict=True))
            if not r["mouth"] or r["engine"]:
                continue
            team[hero] = jobs[name]
            game = Remainder(tuple(team), cost, mode, seed, maps[mode], hero, "ordinary")
            require(not game.enter() and full.finish(game) == arms[0], "intervention before the checkpoint")
            ledger = Counter()
            game.restart(ledger)
            v = full.finish(game)
            updated.append([name, mode, [ledger[k] for k in FIELDS], v])
        rows.append([s, updated])
    (out / f"{i}.json").write_text(json.dumps(rows, separators=(",", ":")))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("choice_continue", sys.argv[1:-1], int(sys.argv[-1]))
