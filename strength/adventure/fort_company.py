"""Four-, five- and six-person sensitivity only. Selection predates the first roll."""

import json
import sys
from collections import Counter
from pathlib import Path

from .chain_catalog import require
from .fort_encounter import Encounter
from .fort_trials import SIGNATURE, fields, load, participants, roster
from .fort_units import Body, Control
from .landro_return import Stream
from .militia_replay import tasks
from .station_trials import dispatch

BATCHES = (936151, 936161)
N = 64
# Add one preselected archer and then a full caster. No character is
# chosen because of a feature revealed on entering the station.
EXTRA = ("Fighter", "Wizard")
GROUPS = ("Ref", "Bard", "adventurers", "mobile")
PLANS = {
    "four": (4, 0, False, "none"),
    "fourReady": (4, 0, True, "none"),
    "fourBoth": (4, 0, True, "both"),
    "five": (5, 0, False, "none"),
    "six": (6, 0, False, "none"),
    "sixty": (6, 9, False, "none"),
    "hundred": (6, 17, False, "none"),
    "long": (6, 18, False, "none"),
    "ready": (6, 0, True, "none"),
    "ring": (6, 0, True, "ring"),
    "wand": (6, 0, True, "wand"),
    "both": (6, 0, True, "both"),
    "longReady": (6, 18, True, "none"),
    "longBoth": (6, 18, True, "both"),
}


def delivery(rewards, claimed, delivered, attuned):
    require(
        len(rewards) <= 2 and len(rewards) == len(set(rewards)) and set(rewards) <= {"ring", "wand"},
        "duplicate reward",
    )
    require(0 <= attuned <= delivered <= claimed <= len(rewards), "no credit before receipt")
    return rewards[:attuned]


class Company(Encounter):
    def __init__(self, group, seed, mode, panel, plan, *, trace=False):
        size, steps, prepare, arm = PLANS[plan]
        require(len(group) == size, "wrong party size")
        super().__init__(group[:4], seed, mode, panel, Control(prepared=prepare, march=steps), trace=trace)
        for i, position in enumerate(((-3, -6), (0, -6))[: size - 4], 4):
            self.party.append(Body(i, position, group[i]))
        self.wand = self.ring = self.donor = None
        self.broken = False
        self.charges = 0
        self.stored = None
        rewards = ("ring", "wand") if arm == "both" else () if arm == "none" else (arm,)
        self.rewards = delivery(rewards, len(rewards), len(rewards), len(rewards))
        self.audit()

    def prelude(self):
        if "ring" in self.rewards:
            # Only an attuned ring with five free levels. No free spell
            # is generated from the unspecified contents of the reward.
            self.donor = next(
                (c for c in self.party if "Wall of Force" in c.available and c.slot(5) == 5), None
            )
            if self.donor:
                self.ring = max(
                    (c for c in self.party if c is not self.donor),
                    key=lambda c: (c.level("Fighter") >= 2, c.saves[2], -c.i),
                )
                self.stored = self.donor.pay("Wall of Force", 5)
                require(self.stored == 5, "overfilled ring")
                self.note("fill", self.donor.i, self.ring.i, self.stored)
        if "wand" in self.rewards:
            self.wand = next(
                (
                    h
                    for h in reversed(self.party)
                    if h is not self.ring and (h.level("Wizard") or h.card.trick and any(h.slots0))
                ),
                None,
            )
            if self.wand:
                self.charges = 7
        super().prelude()

    def offense(self, p, targets):
        caster = self.enemy["rendelith"]
        if (
            p is self.ring
            and self.stored
            and self.force is None
            and not p.focus
            and caster in targets
            and self.room.gate.blocked
            and self.sight(p, caster, 120)
            and all(self.dist(u, caster) > 5 for u in self.present() if u != caster)
        ):
            self.stored = 0
            self.force = caster.i
            self.set_focus(p, "Wall of Force", 5, [caster], 100)
            self.free(caster)
            self.note("empty-ring", p.i, caster.i)
            return True
        # A stress arm tests using this instead of a fallback cantrip;
        # normal paid controls and offensive slots remain available first.
        if super().offense(p, targets):
            return True
        if p is self.wand and self.charges and not self.broken:
            t = next((u for u in targets if u.awake and self.sight(p, u, 60)), None)
            if t:
                self.charges -= 1
                if not self.save(t, 2, 15, "wand", magic=True):
                    self.disable(t, ("wand", p.i, 15))
                    t.wand_ends = self.tick + 10
                    self.notify(p, "stopped", t)
                    self.record["wandAgainst"] += 1
                if not self.charges:
                    self.broken = self.roll("ashes") == 1
                return True
        return False

    def turn_end(self, p):
        super().turn_end(p)
        if (
            p.stun
            and p.stun[0] == "wand"
            and (self.tick >= p.wand_ends or self.save(p, 2, 15, "wand-retry", magic=True))
        ):
            p.stun = None

    def result(self):
        result = super().result()
        result["size"] = len(self.party)
        result["loaded"] = int(self.donor is not None)
        result["spentRing"] = int(self.donor is not None and not self.stored)
        result["assignedWand"] = int(self.wand is not None)
        result["wandUses"] = 7 - self.charges if self.wand else 0
        result["wandWorked"] = self.record["wandAgainst"]
        result["wandLost"] = int(self.broken)
        return result


def sample(job, batch, cohort, maps, styles=PLANS, limit=N):
    out = {m + "/" + tag: Counter() for m in maps for tag in styles}
    examples = {}
    for i in range(limit):
        seed = batch * 10000 + i
        crew = participants(job, seed)
        stream = Stream(seed)
        team = crew + tuple(stream.hand(cohort[cls], j) for j, cls in enumerate(EXTRA, 4))
        for mode, panel in maps.items():
            reference = {}
            for tag in styles:
                size = PLANS[tag][0]
                game = Company(team[:size], seed, mode, panel, tag)
                try:
                    row = game.play()
                except Exception as exc:
                    raise ValueError((job[0], batch, seed, mode, tag, game.tick, game.owner)) from exc
                label = mode + "/" + tag
                ref = reference.get(
                    {
                        "fourBoth": "fourReady",
                        "ring": "ready",
                        "both": "ready",
                        "wand": "ready",
                        "longBoth": "longReady",
                        "sixty": "six",
                        "hundred": "six",
                        "long": "six",
                        "ready": "six",
                        "longReady": "long",
                    }.get(tag, "four"),
                    row,
                )
                reference[tag] = row
                result = out[label]
                result["stop-" + row.pop("stop")] += 1
                result.update(row)
                result["gain"] += int(row["allied"] and not ref["allied"])
                result["loss"] += int(not row["allied"] and ref["allied"])
                if row["allied"]:
                    examples.setdefault(label, seed)
    return job[0], batch, out, examples


def work(args):
    *paths, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    data = load(paths, SIGNATURE)
    choices = {t[0][0]: t[1] for t in tasks(data) if t[0][0] in EXTRA and t[0][-1] == "Ref"}
    panels, _ = fields()
    jobs = [(t, b) for t in roster(data, "roster") if t[0][3] in GROUPS for b in BATCHES]
    result = [sample(t, b, choices, panels) for t, b in jobs[i::n]]
    (out / f"{i}.json").write_text(json.dumps(result), encoding="utf8")


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("fort_company", sys.argv[1:-1], int(sys.argv[-1]))
