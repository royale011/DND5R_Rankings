"""Why is an outcome open? Observe the actual stop. Never decide an extra execution or pardon."""

import gzip
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from unittest.mock import patch

from strength.storage import ROOT

from . import interpret_bank as bank
from . import interpret_report as report
from . import secure_portal as portal
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .station_trials import dispatch
from .validation import digest

FIELDS = ("n", "safe", "dead", "stable", "dying", "standing", "unable", "joined")
MODES = ("square", "alternating")


def status(z, members, group):
    safe, dead = ("safe", "dead") if group == "team" else ("patrol", "patrolDead")
    size = 4 if group == "team" else 3
    people = {p.i: p for p in members}
    seen = Counter(n=1, safe=z[safe].bit_count(), dead=z[dead].bit_count(), joined=z["joined"])
    for i in range(size):
        if (z[safe] | z[dead]) >> i & 1:
            continue
        p = people[i + (0 if size == 4 else 4)]
        require(not p.life.dead, "death listed as open")
        k = "stable" if p.life.stable else "dying" if p.life.dying else "standing" if p.awake else "unable"
        seen[k] += 1
    require(sum(seen[k] for k in FIELDS[1:-1]) == size, "missing person")
    return seen


def measure(args):
    frames = []
    saved = portal.frame

    def capture(f, g, arrived=False):
        result = saved(f, g, arrived)
        frames.append((f, g, arrived))
        return result

    class Observation(bank.Mind):
        def initialize(self, hero):
            super().initialize(hero)
            games.append(self)

    games = []
    with patch.object(portal, "frame", capture):
        row = bank.fight.attempt(*args, bank.ARM, battle=Observation)
    (g,) = games
    z = dict(zip(bank.fight.FIELDS, row[0], strict=True))
    if z["trip"]:
        require(not frames, "duplicate transport")
        a = "home"
        b = (
            "aboard"
            if z["present"] == 7
            else "fightLimit"
            if g.tick >= 60 and any(p.hp or p.life.dying for p in g.men) and g.live()
            else "leftBehind"
        )
        team = ()
        men = g.men
    else:
        ((f, trail, arrived),) = frames
        a = "station-" + ("home" if arrived else str(f.finished)) if f else "trail-" + str(trail.finished)
        b = "trail-" + str(trail.finished)
        team = f.party[:4] if f else trail.team
        men = trail.men
    return row, [(a, status(z, team, "team")), (b, status(z, men, "patrol"))]


def part(args):
    *folders, health, bankdir, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    jobs, options, panels, cost = bank.trial.load(folders, health, "whole")
    book = dict(json.loads((bankdir / "sums.json").read_bytes()))
    selected = [(j, k[0], deck) for j, (k, deck) in enumerate(jobs) if k[0] in bank.trial.study.CANDIDATES]
    require(len(selected) == 15, "wrong roles")
    result = []
    for s, seats, trio in sorted(bank.trial.cases("whole"))[i::n]:
        old = json.loads(gzip.decompress((bankdir / f"{s}.json.gz").read_bytes()))
        require(digest(old) == book[s], "changed whole")
        baseline = list(bank.expand(old[2]))
        hero = seats.index(0)
        rng = bank.trial.base.Stream(s)
        crew = [rng.hand(options[trio[k - 1]], j) if k else None for j, k in enumerate(seats)]
        forms = [""] * 4
        cases = []
        for j, name, deck in selected:
            h = crew[hero] = rng.hand(deck, hero)
            forms[hero] = bank.trial.choose(name, h)
            for pos, (mode, panel) in enumerate(sorted(panels.items())):
                before, after = baseline[j * 2 + pos]
                row, seen = measure((crew, forms, hero, s, mode, panel, cost))
                require(digest(row) == digest(after or before), "different result")
                cases.append([name, mode, seen])
        result.append([s, cases])
    (out / f"{i}.json").write_text(json.dumps(result, separators=(",", ":")))


def build(source, bankdir, out):
    require(not out.exists() and not out.resolve().is_relative_to(ROOT), "outside workspace")
    data = json.loads((source / "sums.json").read_bytes())
    info = report.public()
    book = dict(json.loads((bankdir / "sums.json").read_bytes()))
    require(digest(sorted(book.items())) == info["trials"]["roster"]["source"], "different inputs")
    totals = defaultdict(Counter)
    for (seed, _, _), (s, records) in zip(sorted(bank.trial.cases("whole")), data, strict=True):
        require(s == seed and len(records) == 30 and len({(n, m) for n, m, _ in records}) == 30, "lost case")
        for name, m, seen in records:
            for group, (stop, c) in zip(("team", "patrol"), seen, strict=True):
                totals[name, m, s // 10000, group, stop].update(c)
                if name != "Ref" and "/" not in name:
                    totals["13", m, s // 10000, group, stop].update(c)
    rows = [
        {"identity": k, "mode": m, "batch": b, "group": g, "stop": t, **{p: q[p] for p in FIELDS}}
        for (k, m, b, g, t), q in sorted(totals.items())
    ]
    with gzip.open(report.PUBLIC / "batches.csv.gz", "rt", encoding="utf-8-sig") as fp:
        import csv

        prior = {
            (x["identity"], x["mode"], int(x["batch"])): x
            for x in csv.DictReader(fp)
            if x["study"] == "roster" and x["arm"] == "mind" and x["identity"] in bank.trial.study.CANDIDATES
        }
    for k, ref in prior.items():
        for g, names in (
            ("team", ("team", "dead", "open")),
            ("patrol", ("patrol", "patrolDead", "patrolOpen")),
        ):
            t = sum((v for key, v in totals.items() if key[:3] == k and key[3] == g), Counter())
            require(
                t["n"] == 286
                and t["joined"] == int(ref["joined"])
                and [t["safe"], t["dead"], sum(t[n] for n in FIELDS[3:7])] == [int(ref[n]) for n in names],
                "lost outcomes",
            )
    require(len(prior) == 60, "lost reference")
    out.mkdir()
    meta = {
        "input": sha((report.PUBLIC / "audit.json").read_bytes()),
        "code": sha(Path(__file__).read_bytes()),
        "rankEligible": False,
        "results": digest(data),
        "file": save(out, "fates", rows),
    }
    (out / "audit.json").write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n")
    print(len(data), len(rows))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        part(sys.argv[2:])
    elif sys.argv[1] == "report":
        build(*map(Path, sys.argv[2:]))
    else:
        dispatch("patrol_fates", sys.argv[1:-1], int(sys.argv[-1]))
