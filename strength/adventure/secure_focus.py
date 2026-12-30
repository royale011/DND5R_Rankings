"""Trace each Focus expense, two independent refills and alternative committed plans."""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from . import secure_day as day
from . import secure_features as power
from . import secure_trials as t
from .chain_catalog import require
from .relay_trials import BASE, depart, resume, settle
from .roles_loadout import Member, uses
from .station_trials import dispatch

PROBES = {
    "Elements": ("standard", "close", "noAttune"),
    "Long Death": ("standard", "reserve3", "reserve6", "noMastery"),
}
KEYS = (
    "road",
    "safe",
    "dead",
    "self",
    "allies",
    "joined",
    "arrived",
    "roadExp",
    "stationExp",
    "roadSave",
    "stationSave",
    "prayer",
    "metabolism",
    "left",
    "attune",
    "attacks",
    "remote",
    "critical",
    "lostAtOne",
    "killed",
    "ready",
    "help",
    "swings",
)


class Counted(Member):
    expense = 0

    def debit(self, k, n=1):
        super().debit(k, n)
        if k == "focus":
            self.expense += n


class Checks:
    def turn_start(self, p):
        if uses(p, "Long Death") and p.awake and self.owner == p.i:
            self.record["ready"] += 1
        return super().turn_start(p)

    def route(self, p, q, reach, avoid=False):
        if self.option == "close" and uses(p, "Elements"):
            return super(power.Powers, self).route(p, q, reach, avoid)
        return super().route(p, q, reach, avoid)

    def offensive_turn(self, p):
        if not uses(p, "Long Death"):
            return super().offensive_turn(p)
        # Lock only voluntary offensive uses. The ordinary movement and
        # defensive windows remain outside this choice.
        held = min(p.stock["focus"], {"reserve3": 3, "reserve6": 6}.get(self.option, 0))
        p.stock["focus"] -= held
        try:
            return super().offensive_turn(p)
        finally:
            p.stock["focus"] += held

    def damage(self, p, amount, source, kind, **kw):
        if uses(p, "Long Death"):
            if amount > 0 and p.hp == 1:
                self.record["lostAtOne"] += 1
            if self.option == "noMastery":
                return super(power.Powers, self).damage(p, amount, source, kind, **kw)
        if self.frame and self.frame[1] is p and source == self.frame[2]:
            a = self.frame[0]
            if isinstance(a, Counted):
                self.record["critical"] += int(kw.get("critical", False))
                self.record["killed"] += amount >= p.hp
        return super().damage(p, amount, source, kind, **kw)

    def attack(self, p, q, *args, **kw):
        if isinstance(p, Counted):
            self.record["swings"] += 1
            self.record["remote"] += int(self.dist(p, q) > 5)
        return super().attack(p, q, *args, **kw)

    def heal(self, p, q, *args):
        if isinstance(p, Counted):
            self.record["help"] += 1
        super().heal(p, q, *args)


def one(crew, h, seed, m, panel, cost, name, tag):
    g = Pass(crew, seed, m, panel)
    g.option = tag
    for j, card in enumerate(crew):
        cls = Counted if j == h else Member
        g.party[j] = cls(
            j, g.party[j].pos, card, cost[t.t.profile.key(card)], name if j == h and tag != "noAttune" else ""
        )
    g.team = g.party[:4]
    g.play()
    row, s = settle(g, BASE, h)
    f = None
    p = s.team[h]
    prayer = metabolism = 0
    require(p.expense + p.stock["focus"] == 13, "unearned focus on the road")
    if row["trail"]:
        d = depart(s)
        if d.ready:
            stage = type("TestStation", (Keep,), {"option": tag})
            final, f = resume(s, crew, h, seed, panel, d, controller=stage)
            row.update(final)
            prayer = p.expense if final["prayer"] and h in d.walking else 0
            metabolism = p.expense if h in f.recovered else 0
            require(not (prayer and metabolism), "two refills")
    q = f.party[h] if f else p
    require(q.expense + q.stock["focus"] == 13 + prayer + metabolism, "unearned focus after travel")

    def events(room, action):
        return room.record["power", h, action] if room else 0

    from .roles_day import patrol

    members = f.party[:4] if f else s.team
    # The station summary holds its local subtotal. Replace it with the
    # actual cumulative debit. Counter.update would add that subtotal twice.
    row = defaultdict(int, row)
    row.update(patrol(s, f, row["joined"]))
    row.update(
        dead=day.positions(members, lambda t: t.life.dead),
        dying=day.positions(members, lambda t: t.life.dying),
        up=day.positions(members, lambda t: t.awake),
        slots=sum(len(t.used) for t in members),
        ownSlots=len(q.used),
    )
    details = Counter()
    stats = s.record + (f.record if f else Counter())
    out = day.snapshot(row, s, f, h, details)
    fields = dict(zip(day.FIELDS, out, strict=True))
    safe = fields["safe"]
    own = safe >> h & 1
    data = (
        fields["patrol"].bit_count(),
        safe.bit_count(),
        fields["dead"].bit_count(),
        own,
        safe.bit_count() - own,
        fields["joined"],
        fields["dispatch"],
        p.expense,
        q.expense - p.expense,
        events(s, "mastery"),
        events(f, "mastery"),
        prayer,
        metabolism,
        q.stock["focus"],
        events(s, "attune") + events(f, "attune"),
        events(s, "elementStrike") + events(f, "elementStrike"),
        *(stats[x] for x in ("remote", "critical", "lostAtOne", "killed", "ready", "help", "swings")),
    )
    require(len(data) == len(KEYS), "wrong trace")
    return out.hex(), data


class Pass(Checks, power.Trail):
    pass


class Keep(Checks, power.Keep):
    pass


def plans():
    yield from t.series("all")
    yield from t.t.independent()


def work(args):
    *paths, health, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    cards = t.t.trials.load(paths, t.t.trials.SIGNATURE)
    jobs = {k[0]: v for k, v in t.t.pick(cards, "whole") if power.PACKAGES.get(k[0]) in PROBES}
    options = t.t.trials.teams.choices(cards)
    maps, _ = t.t.trials.day.fields()
    cost = t.t.profile.catalogue(health, cards)
    results = []
    for seed, seats, trio in list(plans())[i::n]:
        h = seats.index(0)
        stream = t.t.Stream(seed)
        entries = []
        for identity, hands in jobs.items():
            crew = tuple(
                stream.hand(hands if not ix else options[trio[ix - 1]], j) for j, ix in enumerate(seats)
            )
            name = power.prepared(identity, crew[h])
            for m, panel in maps.items():
                for tag in PROBES[name]:
                    try:
                        entries.append([identity, m, tag, *one(crew, h, seed, m, panel, cost, name, tag)])
                    except Exception as ex:
                        raise ValueError((seed, identity, m, tag)) from ex
        results.append([seed, entries])
    (out / f"{i}.json").write_text(json.dumps(results, separators=(",", ":")), encoding="utf8")


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("secure_focus", sys.argv[1:-1], int(sys.argv[-1]))
