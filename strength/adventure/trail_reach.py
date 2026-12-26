"""Can a rescuer cross the actual space and still pay for the intervention?"""

import json
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from strength.damage.named_cards import card
from strength.function.named_profiles import inputs
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from .chain_catalog import require
from .militia_replay import draw, tape
from .trail_after import follow
from .trail_cards import CURE, HEAL, load
from .trail_paths import prepare
from .trail_rescue import Relief
from .trail_round import Field, Round, assemble
from .trail_trials import SEEDS, SIGNATURE, STARTS, conditions, group
from .validation import digest


@dataclass(frozen=True)
class Approach:
    skill: str
    target: int
    path: dict
    payment: str


def plan(lead, options, fallen, *, monk=False, spent=False):
    """No future rolls or hidden death ledger. Only a known, paid path."""
    h = lead.hand
    speed = h.entry.seat.speed
    for j in fallen:
        safe, withdraw = options[0][j], options[1][j]
        if safe and safe["feet"] <= 2 * speed:
            dash = safe["feet"] > speed
            if lead.pool:
                return Approach("lay", j, safe, "dash" if dash else "walk")
            if not dash:
                return Approach("medicine", j, safe, "walk")
            if h.entry.seat.swift:
                return Approach("medicine", j, safe, "bonus")
            if lead.fighter >= 2 and not spent:
                return Approach("medicine", j, safe, "surge")
        if withdraw and not spent and monk and withdraw["feet"] <= 2 * speed:
            return Approach("medicine", j, withdraw, "focus")
    return None


class Mobile(Relief):
    def __init__(self, g, options, monk, spent, cure):
        super().__init__(g.turns, g.kit, g.line)
        self.game = g
        self.options = options
        self.monk = monk
        self.spent = spent
        self.cure = cure
        self.cast = False
        self.trip = None
        self.roll = None
        self.result = 0
        self.exposed = False

    def act(self, i, remaining, frame):
        if i or not self.approach(frame):
            super().act(i, remaining, frame)

    def approach(self, frame):
        # Isolate actions after both observed enemy turns. No later
        # enemy attack is silently redirected by this movement.
        g = self.game
        if self.line.turned != 7 or self.t.state.down():
            return False
        fallen = [
            j
            for j in range(3)
            if not self.line.hp[j]
            and not (self.attempted >> j & 1)
            and not (self.line.mode.death_known and self.line.dead >> j & 1)
        ]
        if not fallen:
            return False
        p = self.t.people[0]
        c = self.kit[0].aid
        if p.prone or (g.pressure and any(v == 0 for _, v in g.pressure.grabbed)):
            return False
        # Use available ranged healing from the original control first.
        if any(frame["distances"][0][7 + j] <= 60 for j in fallen) and (
            c.heal is not None or c.mass is not None or any(p.h.knows(n) for n in (HEAL, CURE))
        ):
            return False
        targets = [j for j in fallen if c.pool or not self.line.stable >> j & 1]
        self.trip = plan(c, self.options[g.flags], targets, monk=self.monk, spent=self.spent)
        v = self.trip
        if not v:
            return False
        path = v.path
        j = v.target
        self.exposed = any(d <= 10 for d in path["reach"][4:7])
        self.t.links = [list(x) for x in self.t.links]
        for k in (1, 2, 3):
            self.t.links[0][k] = self.t.links[k][0] = path["reach"][k]
        self.line.aura = [p.h.aura if d <= 10 else 0 for d in path["reach"][7:]]
        self.line.event("crossing", v.skill, v.payment, j, path["feet"], path["path"][-1])
        if v.skill == "lay":
            require(self.t.lay[0] > 0, "spent healing pool")
            self.t.lay[0] -= 1
            if not self.line.dead >> j & 1:
                self.line.recovery(j, 1, "Lay on Hands")
                self.result = 1
        elif self.cure is not None and p.price(1) is not None:
            # Use the ordinary action for the spell; Action Surge may
            # supply the Dash but cannot itself supply the Magic action.
            p.h = p.h._replace(spells=(*p.h.spells, "Cure Wounds"))
            require(p.spend("Cure Wounds", 1), "unpaid rescue")
            self.cast = True
            if not self.line.dead >> j & 1:
                amount = g.dice.damage(f"road/cure-touch/{j}", 2 * p.uses[-1][1], 8) + self.cure
                self.line.recovery(j, max(1, amount), "Cure Wounds")
                self.result = 1
        else:
            check = p.h.entry.seat.actor["Medicine"]
            roll = g.dice.d(f"road/medicine/0/{j}")
            self.roll = roll
            score = max(check.floor, roll) + check.modifier
            if score >= 10 and not self.line.dead >> j & 1:
                self.line.stable |= 1 << j
                self.line.passed[j] = self.line.fails[j] = 0
                self.result = 1
        return True


def play(game, options, monk=False, spent=False, cure=None):
    r = game.relief = Mobile(game, options, monk, spent, cure)
    result = game.play()
    p = r.trip
    method = p.payment if p else None
    solo = follow(game, False)
    aided = follow(game, True)
    return {
        "moved": int(bool(p)),
        "feet": p.path["feet"] if p else 0,
        "nearEnemy": int(r.exposed),
        "surge": int(method == "surge"),
        "focus": int(method == "focus"),
        "bonusDash": int(method in ("bonus", "focus")),
        "actionDash": int(method in ("dash", "surge")),
        "lay": int(p is not None and p.skill == "lay"),
        "cure": int(r.cast),
        "check": int(r.roll is not None),
        "tended": r.result,
        **{
            k: result[k]
            for k in (
                "up",
                "allUp",
                "partyDown",
                "acting",
                "recovered",
                "helpedUp",
                "soldierTurns",
                "slots",
                "stable",
                "pool",
                "unresolved",
            )
        },
        "solo_safe": solo["safe"],
        "help_safe": aided["safe"],
        "help_all": aided["all"],
        "help_awake": aided["awake"],
    }


def source(root, key):
    if key[1] != "build":
        return False, None
    signed = card(root / "cards", key[0], 13, key[2])
    ability = inputs(signed)
    cls = ability["spell_owners"].get("Cure Wounds")
    mod = None
    if cls and "Cure Wounds" in ability["known"]:
        mod = signed["spellcasting"][cls]["mod"]
    return signed["levels"].get("Monk", 0) >= 2, mod


def sample(task, worlds, paths, name, batch, access=(False, None)):
    arms = conditions(name)
    monk, cure = access
    output = {m + "/" + tag: Counter() for m in worlds for tag in ("quietSaves", "spent", "quiet", "touch")}
    for i in range(STARTS[name]):
        seed = batch * 10000 + i
        kit = assemble(draw(task, seed))
        dice = tape(seed)
        lead = kit[0].aid
        step = monk or lead.hand.running
        for mode, field in worlds.items():
            full = None
            for tag in ("quietSaves", "spent", "quiet", "touch"):
                spent = tag == "spent"
                if (spent and not (step or lead.fighter >= 2)) or (tag == "touch" and cure is None):
                    record = full
                else:
                    g = Round(field, kit, dice, arms["quietSaves" if spent or tag == "touch" else tag])
                    record = play(g, paths[mode], step, spent, cure if tag == "touch" else None)
                    if tag == "quietSaves":
                        full = record
                output[mode + "/" + tag].update(record)
    return task[0], batch, output


def worker(args):
    name = args[0]
    *paths, out = map(Path, args[1:8])
    i, n = map(int, args[8:])
    roster = load(*paths, SIGNATURE)
    boards, frames, plans, choice = prepare()
    scenes = {k: Field(b, frames[k]) for k, b in boards.items() if k not in choice["quarantined"]}
    jobs = [(t, b) for t in group(roster, name) for b in SEEDS[name]]
    results = []
    for task, batch in jobs[i::n]:
        if any(
            a.aid.pool
            or a.aid.fighter >= 2
            or a.aid.hand.entry.seat.swift
            or a.aid.hand.entry.seat.speed >= 50
            for a, _ in task[1]
        ):
            results.append(sample(task, scenes, plans, name, batch, source(paths[0], task[0])))
    (out / f"{i}.json").write_text(json.dumps(results), encoding="utf8")


def execute(name, files, n):
    out = Path(files[-1])
    require(
        name in SEEDS and not out.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16,
        "external workspace",
    )
    out.mkdir()
    jobs = [
        Job(
            str(i),
            (
                sys.executable,
                "-B",
                "-m",
                "strength.adventure.trail_reach",
                "part",
                name,
                *files,
                str(i),
                str(n),
            ),
            timeout=2300,
        )
        for i in range(n)
    ]
    for r in run_jobs(jobs, n):
        require(r.exitcode == 0, str(r.stderr[-1100:]))
    total = sorted(z for i in range(n) for z in json.loads((out / f"{i}.json").read_bytes()))
    (out / "sums.json").write_text(json.dumps(total, separators=(",", ":")), encoding="utf8")
    print(name, digest(total))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        worker(sys.argv[2:])
    else:
        execute(sys.argv[1], sys.argv[2:9], int(sys.argv[9]))
