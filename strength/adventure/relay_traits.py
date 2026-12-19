"""Two controlled activation checks on the same 13th-level rosters. No tier scores."""

import json
import sys
from pathlib import Path

from . import relay_trials as study
from .chain_catalog import require
from .fort_trials import SIGNATURE, load
from .landro_return import Stream, weights
from .relay_march import depart
from .relay_rescue import Rescue
from .relay_station import Station, resume
from .station_trials import dispatch

ASSASSIN = "Rogue/Assassin/XPHB"
BERSERKER = "Barbarian/Path of the Berserker/XPHB"
OPTIONS = {
    "Rogue": ("legacy", "aim", "initiative", "assassinate"),
    "Barbarian": ("legacy", "thrown", "frenzy", "both"),
}
STAGES = (
    "trail",
    "continued",
    "four",
    "court",
    "roof",
    "joined",
    "heroDied",
    "fighterDead",
    "patrolLoss",
    "casualties",
    "window",
)
EFFECTS = (
    "openingEdge",
    "openingHit",
    "aim",
    "sneak",
    "rageThrow",
    "frenzy",
    "bonus",
    "retaliated",
    "ended",
    "spentAttack",
)


class Interrupted(Exception):
    """A creature was killed by an immediate reaction during its own turn."""


class Tactics:
    frame = None

    def rolls(self):
        self.taken = set()
        self.attacking = set()
        self.triggered = set()
        self.starts = {}
        super().rolls()

    def advantage(self, key, good=False, bad=False, faces=20):
        if key.startswith("init/") and key[5:].isdigit():
            h = self.party[int(key[5:])]
            if getattr(h, "probe", None) in ("initiative", "assassinate"):
                good = True
        return super().advantage(key, good, bad, faces)

    def round_turn(self, uid):
        self.taken.add(uid)
        try:
            super().round_turn(uid)
        except Interrupted:
            require(uid in self.enemy and not self.enemy[uid].hp, "living actor lost a turn")
            self.record["ended"] += 1

    def turn_start(self, p):
        super().turn_start(p)
        self.starts[p.i] = p.pos

    def attack(self, p, q, key, *args, **kwargs):
        probe = getattr(p, "probe", None)
        turn = (self.tick, p.i)
        mine = self.owner == p.i
        tool = kwargs.get("tool")
        if probe and probe != "legacy" and tool:
            self.record["spentAttack"] += 1
            if probe in ("aim", "initiative", "assassinate"):
                if probe == "assassinate" and self.tick == self.start + 1 and q.i not in self.taken:
                    kwargs["edge"] = True
                    self.record["openingEdge"] += 1
                if (
                    not kwargs.get("edge")
                    and mine
                    and p.bonus
                    and p.pos == self.starts.get(p.i)
                    and turn not in self.attacking
                ):
                    p.bonus = False
                    if probe != "assassinate":
                        p.pace = p.move = 0
                    kwargs["edge"] = True
                    self.record["aim"] += 1
            if probe in ("thrown", "frenzy", "both") and tool.name in ("Greataxe", "Handaxe"):
                if p.rage and mine and turn not in self.attacking:
                    p.advantage = True
                kwargs["edge"] = p.advantage
            if mine:
                self.attacking.add(turn)
        frame = self.frame
        self.frame = (p, q, key, tool, p.sneak)
        try:
            return super().attack(p, q, key, *args, **kwargs)
        finally:
            self.frame = frame

    def damage(self, p, amount, source, kind, *, critical=False, packet=None):
        foe = None
        if self.frame and self.frame[1] is p and self.frame[2] == source:
            foe, _, key, tool, earlier = self.frame
            spec = getattr(foe, "probe", None)
            if spec and tool:
                if not earlier and foe.sneak:
                    self.record["sneak"] += 1
                    if spec == "assassinate" and self.tick == self.start + 1:
                        self.record["openingHit"] += 1
                        self.record["bonus"] += 13
                        amount += 13
                if spec in ("thrown", "frenzy", "both") and foe.rage and tool.name in ("Greataxe", "Handaxe"):
                    # The baseline already bills +3 in melee.
                    if tool.name == "Handaxe" and tool.limit > 5:
                        self.record["rageThrow"] += 1
                        amount += 3
                    turn = self.tick, foe.i
                    if (
                        spec in ("frenzy", "both")
                        and self.owner == foe.i
                        and foe.advantage
                        and turn not in self.triggered
                    ):
                        self.triggered.add(turn)
                        self.record["frenzy"] += 1
                        extra = self.total(key + "/frenzy", 6 if critical else 3, 6)
                        self.record["bonus"] += extra
                        amount += extra
        elif self.owner in self.enemy and source in ("slam", "crush"):
            foe = self.enemy[self.owner]
        lost = super().damage(p, amount, source, kind, critical=critical, packet=packet)
        if (
            getattr(p, "probe", None) == "both"
            and amount > 0
            and foe
            and not foe.card
            and p.awake
            and foe.awake
            and p.react
            and self.sight(p, foe, 5)
        ):
            p.react = False
            self.record["retaliated"] += 1
            self.weapon(p, foe, p.card.close, "retaliate/" + str(foe.i), reaction=True)
            if not foe.hp and self.owner == foe.i:
                raise Interrupted
        return lost


class Road(Tactics, Rescue):
    pass


class Fort(Tactics, Station):
    pass


def run(crew, hero, seed, mode, panel, spec, trace=False):
    g = Road(crew, seed, mode, panel, trace=trace)
    g.team[hero].probe = spec
    g.play()
    data, s = study.settle(g, study.BASE, hero)
    f = None
    if g.finished == "cleared":
        d = depart(s)
        if d.ready:
            summary, f = resume(s, crew, hero, seed, panel, d, trace=trace, controller=Fort)
            data.update(summary)
        else:
            data["fighterDead"] = data["heroDied"]
    else:
        data["fighterDead"] = data["heroDied"]
    for key in EFFECTS:
        data[key] = g.record[key] + (f.record[key] if f else 0)
    return [data[key] for key in STAGES + EFFECTS], s, f


def picks(cards):
    return {
        cls: weights(cards[cls, "subclass" if "/" in cls else "base", "", 13])
        for cls in ("Rogue", "Barbarian", ASSASSIN, BERSERKER)
    }


def sample(plan, options, variants, panels):
    seed, order, trio = plan
    hero = order.index(0)
    stream = Stream(seed)
    out = {}
    for cls, spells in OPTIONS.items():
        for spec in spells:
            named = spec in ("initiative", "assassinate", "frenzy", "both")
            identity = (ASSASSIN if cls == "Rogue" else BERSERKER) if named else cls
            party = tuple(
                stream.hand(variants[identity] if not n else options[trio[n - 1]], j)
                for j, n in enumerate(order)
            )
            for mode, panel in panels.items():
                try:
                    row, _, _ = run(party, hero, seed, mode, panel, spec)
                except Exception as exc:
                    raise ValueError((seed, identity, mode, spec)) from exc
                out[mode + "/" + cls + "/" + spec] = row
    return seed, out


def work(args):
    *paths, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    cards = load(paths, SIGNATURE)
    opts = study.teams.choices(cards)
    variants = picks(cards)
    maps, _ = study.day.fields()
    jobs = list(study.schedule("fresh"))
    result = [sample(plan, opts, variants, maps) for plan in jobs[i::n]]
    (out / f"{i}.json").write_text(json.dumps(result), encoding="utf8")


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("relay_traits", sys.argv[1:-1], int(sys.argv[-1]))
