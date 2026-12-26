"""Paired class mechanisms, with a separate pre-existing language control."""

import gzip
import json
import sys
from pathlib import Path

from . import interpret_bank as bank
from . import interpret_cards as cards
from . import interpret_fight as fight
from .chain_catalog import require
from .station_trials import dispatch
from .validation import digest

BANNER = "Fighter/Banneret/FRHoF"
ELOQUENCE = "Bard/College of Eloquence/TCE"
KNOWLEDGE = "Cleric/Knowledge Domain/FRHoF"
SOUL = "Rogue/Soulknife/XPHB"
COMMERCE = "Cleric/Commerce Domain/FoEQuickstone"
CLASSES = {
    "Ref": "none",
    "Fighter": "none",
    BANNER: "polyglot",
    "Bard": "none",
    ELOQUENCE: "speech",
    "Cleric": "none",
    KNOWLEDGE: "mind",
    COMMERCE: "tongues",
    "Rogue": "none",
    SOUL: "whispers",
    "Ranger": "none",
    "Ranger/Fey Wanderer/XPHB": "none",
    "Wizard": "none",
}
STYLES = ("ordinary", "language", "tool", "urgent")
ENVIRONMENTS = ("common", "either")


class Resource(bank.Mind):
    power = "none"
    hurry = False

    def initialize(self, hero):
        super().initialize(hero)
        self.speaker = hero if self.power in ("language", "polyglot", "mind") else None
        if self.power == "tongues":
            self.team[hero].available.add("Tongues")

    def contact(self, p, t, *, gesture=False):
        if not gesture and p.i == self.speaker and t.i == 6:
            telepathy = self.power in ("mind", "whispers")
            return p.awake and t.awake and (telepathy or not p.silenced) and self.sight(p, t, 60)
        return super().contact(p, t, gesture=gesture)

    def disable(self, p, *args, **kwargs):
        super().disable(p, *args, **kwargs)
        if self.power == "whispers" and p.i in (self.hero, 6) and not p.awake:
            self.speaker = None

    def damage(self, p, *args, **kwargs):
        v = super().damage(p, *args, **kwargs)
        if self.power == "whispers" and p.i in (self.hero, 6) and not p.awake:
            self.speaker = None
        return v

    def activate(self, p):
        if (
            self.power not in ("tongues", "speech", "whispers")
            or self.signal is None
            or not self.team[self.signal].awake
            or not self.live()
            or self.receipt.get("activation")
            or 6 in self.tries
            or not self.party[6].awake
            or not self.available(p, [self.party[6]])
            or p.rage
        ):
            return False
        # Never spend the action to duplicate an already confirmed working channel
        # in the conservative branch. An unheard offer isn't usable.
        if not self.hurry and self.channels(p, self.party[6]):
            return False
        speaker = p
        spent = hours = 0
        before = list(p.slots)
        if self.power == "tongues":
            # Component/focus available is an explicit condition. A caster can
            # touch the strongest conscious adjacent negotiator, including self.
            if not p.slot(3):
                return False
            speaker = max(
                (
                    t
                    for t in self.team
                    if t.awake and not t.silenced and self.sight(p, t, 5) and self.sight(t, self.party[6], 60)
                ),
                key=lambda t: (fight.ask.likelihood(t, "single"), t.i == p.i, -t.i),
            )
            spent = self.cast(p, "Tongues", 3, "interpret")
            require(spent >= 3, "no active spell")
        if self.power == "whispers":
            require(p.form == "Soulknife" and p.stock["soul"] > 0, "unfunded link")
            hours = self.roll("whisper-duration", 10)
        self.speaker = speaker.i
        self.receipt["activation"] = [
            self.tick,
            p.i,
            self.power,
            speaker.i,
            p.pos,
            speaker.pos,
            self.party[6].pos,
            before,
            list(p.slots),
            spent,
            hours,
        ]
        p.main = False
        if p.bonus and not p.rage:
            self.aid_allies_bonus(p)
        return True

    def appeal(self, p):
        if p.i == self.hero and self.hurry and self.activate(p):
            return True
        if super().appeal(p):
            return True
        return p.i == self.hero and not self.hurry and self.activate(p)


def role(name, style):
    if style == "ordinary":
        return bank.Mind
    power = "language" if style == "language" else CLASSES[name]
    return type("Equipped", (Resource,), {"power": power, "hurry": style == "urgent"})


def subjects(jobs, root, source):
    data = json.loads((source / "sums.json").read_bytes())
    cards.match(root, data)
    access = [r for r in data if r[0] == COMMERCE]
    require(len(access) == 8 and all("Tongues" in r[-1][0] for r in access), "Tongues not always prepared")
    keys = [(j, k, w) for j, (k, w) in enumerate(jobs) if k[0] in CLASSES]
    require(len(keys) == len(CLASSES) == len({k[0] for _, k, _ in keys}), "changed actors")
    return keys


def trial(case, inputs, selected, archive, verify):
    _, options, panels, cost = inputs
    s, seats, trio = case
    hero = seats.index(0)
    rng = bank.trial.base.Stream(s)
    crew = [rng.hand(options[trio[k - 1]], i) if k else None for i, k in enumerate(seats)]
    forms = [""] * 4
    require(archive[:2] == [s, hero], "unmatched source")
    baseline = list(bank.expand(archive[2]))
    output = []
    for idx, key, hands in selected:
        name = key[0]
        h = crew[hero] = rng.hand(hands, hero)
        extra = name in bank.trial.more.PACKAGES
        forms[hero] = bank.trial.more.prepared(name, h) if extra else bank.trial.choose(name, h)
        for j, (m, panel) in enumerate(sorted(panels.items())):
            original, revised = baseline[2 * idx + j]
            saved = revised or original
            active = "call" in saved[1]
            if not active and not verify:
                continue
            rows = {}
            for arm in ENVIRONMENTS:
                result = []
                cached = {}
                for style in STYLES:
                    cls = role(name, style)
                    power = getattr(cls, "power", "none")
                    code = (
                        "language" if power == "polyglot" else power,
                        power in ("tongues", "speech", "whispers") and style == "urgent",
                    )
                    if not verify and code in cached:
                        result.append(cached[code])
                        continue
                    if not verify and arm == "either" and style == "ordinary":
                        row = saved
                    else:
                        row = fight.attempt(
                            crew, forms, hero, s, m, panel, cost, arm, battle=cls, extra=extra
                        )
                    if not active or (style == "ordinary" and arm == "either"):
                        require(digest(row) == digest(saved), "different reference")
                    require(row[3] == saved[3], "anticipated contact")
                    if code in cached:
                        require(digest(row) == digest(result[cached[code]]), "shortcut disagreement")
                    else:
                        cached[code] = len(result)
                    result.append(row)
                rows[arm] = result
            if active:
                output.append([idx, m, rows])
    return s, output


def part(args):
    *folders, health, spells, bankdir, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    inputs = bank.trial.load(folders, health, "whole")
    selected = subjects(inputs[0], folders[0], spells)
    results = []
    for case in sorted(bank.trial.cases("whole"))[i::n]:
        s = case[0]
        archive = json.loads(gzip.decompress((bankdir / f"{s}.json.gz").read_bytes()))
        row = trial(case, inputs, selected, archive, s in bank.trial.base.SAMPLE)
        (out / f"{s}.json.gz").write_bytes(
            gzip.compress(json.dumps(row, separators=(",", ":")).encode(), mtime=0)
        )
        results.append([s, digest(row)])
    (out / f"{i}.json").write_text(json.dumps(results))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        part(sys.argv[2:])
    else:
        dispatch("interpret_options", sys.argv[1:-1], int(sys.argv[-1]))
