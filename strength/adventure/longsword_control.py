"""Do not reward a label or presume a new build. Give the parent the same paid sword and mastery."""

import sys
from collections import Counter, defaultdict
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from strength.adventure import ability_trials as trial
from strength.adventure import burden_sheets as gear
from strength.adventure.chain_catalog import read, require
from strength.adventure.fort_cards import Tool
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

pilot = trial.pilot
rules = trial.rules
VIKING = rules.CARDS["viking"][0]
ARMS = ("short", "long", "control", "mastery")
# Switching to a two-handed versatile weapon also changes the attack stat.
SWORD = Tool("Longsword", 5, 0, 1, 10, 5, 5)
COST = 1500
LOAD = 300


def stamp():
    blade = read("items-base.json", "/baseitem/118")
    sap = next(
        t
        for t in read("items-base.json", "/itemMastery")
        if t["name"] == "Sap" and t["source"] == "XPHB"
    )
    powers = [
        t
        for t in read("class/class-fighter.json", "/classFeature")
        if t["name"] in ("Weapon Mastery", "Tactical Master") and t["source"] == "XPHB"
    ]
    require(
        blade["source"] == "XPHB"
        and blade["mastery"] == ["Sap|XPHB"]
        and blade["dmg2"] == "1d10"
        and blade["name"] == SWORD.name
        and blade["value"] == COST
        and blade["weight"] * 100 == LOAD
        and len(powers) == 2
        and all(q["level"] <= 13 for q in powers),
        "sword or mastery changed",
    )
    return [
        sha(Path(__file__).read_bytes()),
        trial.stamp(),
        digest([powers, sap, blade]),
        ARMS,
    ]


def take(p, bag, arm):
    require(
        arm in ARMS
        and p.training == (("Fighter", 13),)
        and p.stats[:2] == (0, 5)
        and p.close == Tool("Shortsword", 10, 5, 1, 6, 5, 5)
        and p.far.name == "Longbow"
        and not gear.kit("Fighter", 13)["shield"]
        and not bag.unknown
        and bag.price >= COST
        and bag.load + LOAD <= bag.capacity,
        "unfunded or different build",
    )
    return (
        p if arm == "short" else p._replace(close=SWORD),
        bag._replace(price=bag.price - COST, load=bag.load + LOAD),
    )


class Mastery:
    def rolls(self):
        self.sapped = set()
        self.effects = Counter()
        self.history[getattr(self, "region", None) or self.site].append(self.effects)
        super().rolls()

    def round_turn(self, uid):
        if uid == self.slot:
            self.sapped.clear()
        return super().round_turn(uid)

    def advantage(self, key, good=False, bad=False, faces=20):
        # Only the next actual attack roll. Do not consume on a save or a target selection.
        if (
            self.frame
            and key == self.frame[2] + "/hit"
            and self.frame[0].i in getattr(self, "sapped", ())
        ):
            self.sapped.remove(self.frame[0].i)
            self.effects["consumed"] += 1
            self.effects["fresh"] += int(not bad)
            bad = True
        return super().advantage(key, good, bad, faces)

    def on_hit(self, p, q, key, tool, double, dmg, rider):
        extra = super().on_hit(p, q, key, tool, double, dmg, rider)
        if p.i != self.slot or not tool or tool.name not in ("Shortsword", "Longsword"):
            return extra
        require(p.level("Fighter") == 13 and not q.card, "untrained mastery")
        # Fighter 9 can substitute Sap for Vex. Both swords use the same choice.
        self.sapped.add(q.i)
        self.effects["hits"] += 1
        if self.bonus and self.owner == p.i and "viking" not in self.once:
            require(tool == SWORD and p.card.school == "Viking", "unowned trigger")
            self.once.add("viking")
            self.effects["proficiency"] += 1
            return extra + 5
        return extra


@contextmanager
def use(slot, bonus):
    history = defaultdict(list)

    class Shared(Mastery):
        pass

    Shared.slot = slot
    Shared.bonus = bonus
    Shared.history = history

    class Trail(Shared, rules.mission.play.talk.Mind):
        region = "trail"

    class Station(Shared, rules.mission.FIRST.Delivery):
        region = "station"

    class Hall(Shared, rules.battle.Clash):
        pass

    with (
        patch.object(rules.mission.play.talk, "Mind", Trail),
        patch.object(rules.mission.FIRST, "Delivery", Station),
        patch.object(rules.battle, "Clash", Hall),
    ):
        yield history


def material(cfg, case):
    deck, opt, _boards, _cost = cfg[0]
    team, slot, bags = pilot.assign(case, opt)
    result = {}
    for i, (key, hands) in enumerate(deck):
        if key[0] not in ("Fighter", VIKING):
            continue
        require(len(hands) == 1, "choose a paid hand")
        card, _, pack = hands[0]
        for arm in ARMS[:2] if key[0] == "Fighter" else ARMS[2:]:
            team[slot], bags[slot] = take(card, pack, arm)
            mix = pilot.forge.kits.provision(tuple(bags))
            result[arm] = (tuple(team), slot, key, i, mix)
    require(
        len(result) == 4
        and len({pilot.pack_info(t[-1]) for t in result.values()}) == 1,
        "unequal expense",
    )
    return result


def play(cfg, j):
    case = pilot.draws()[j]
    jobs = material(cfg, case)
    out = []
    for grid in trial.GRIDS:
        items = []
        for arm in ARMS:
            crew, slot, key, i, mix = jobs[arm]
            with use(slot, arm == "mastery") as trace:
                z, paths, _ = trial.run(
                    cfg, case, slot, crew, key, i, grid, mix, "reserve", "off"
                )
            items.append([z, paths, rules.consolidate(trace)])
        require(items[1] == items[2], "disabled subclass diverged from Fighter")
        out.append([grid, items])
    return [case[0], slot, pilot.pack_info(mix), out]


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external"
    )
    if len(sys.argv) == 4:
        out.mkdir()
        (out / "inputs.txt").write_bytes(encode(stamp()))
        jobs = [
            Job(
                str(i),
                [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
                timeout=5500,
            )
            for i in range(n)
        ]
        errors = [
            x.stderr.decode()[-1560:]
            for x in run_jobs(jobs, n)
            if x.exitcode or x.timed_out or x.error
        ]
        require(not errors, str(errors[:1]))
    else:
        cfg = trial.bridge.setup(src)
        for j in range(int(sys.argv[4]), len(pilot.draws()), n):
            (out / f"{j}.json").write_bytes(encode(play(cfg, j)))
