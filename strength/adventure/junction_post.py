"""H2 before the first guard can act. Conditional timing only, no inferred attack or score."""

import json
import subprocess
import sys
from collections import Counter
from fractions import Fraction as F
from functools import cache
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import captive_sentries as original
from . import junction_report as trial
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .ritual_trials import load
from .validation import verify_bundle


def setup(path, level):
    program = """
      const root=process.argv[1]+'/adventure/';
      const {openAmbush}=await import(root+'ambush.mjs');
      const {begin}=await import(root+'well_dice.mjs');
      const {picks,selected}=await import(root+'ambush_turns.mjs');
      const q=JSON.parse(process.argv[2]);begin(q.seed,'event');
      const t=openAmbush({level:q.level,seed:q.seed,deal:q});
      console.log(JSON.stringify(t.party.actors.map(({id,actor:a},i)=>({
        id,cls:a.p.cls,mod:a.p.mod.Stealth,floor:a.p.floor.Stealth,armor:selected(picks[q.level][i]).armor,
        dx:a.p.stat[1],speed:a.p.speed,flags:Object.keys(a.p.flags),sub:a.p.short||null
      }))));
    """
    request = next(q for q in trial.run.cases("full", "deliver", None) if q["level"] == level)
    command = [
        "node",
        "--v8-pool-size=1",
        "--input-type=module",
        "-e",
        program,
        str(path),
        json.dumps(request),
    ]
    party = json.loads(subprocess.check_output(command, text=True))
    require(
        [p["dx"] for p in party] == [2, 2, 2, 3]
        and all(p["speed"] == 30 and not p["flags"] and not p["sub"] and p["floor"] == 1 for p in party),
        "unbound modifiers",
    )
    return party


def min_scores(team):
    mass = {100: F(1)}
    for member in team:
        outcomes = Counter(
            min(i, j) if member["armor"] == "Scale Mail" else i for i, j in product(range(1, 21), repeat=2)
        )
        updated = Counter()
        for dc, p in mass.items():
            for die, n in outcomes.items():
                updated[min(dc, die + member["mod"])] += p * F(n, 400)
        mass = updated
    return mass


def highest(ordinary, surprised):
    # Two ordinary goblins and one boss. A mixed pair forms two groups.
    def cdf(value):
        x = F(value, 20)
        return x**ordinary * (1 - (1 - x) ** 2) ** surprised

    return {d + 2: cdf(d) - cdf(d - 1) for d in range(1, 21)}


def watch(team, alert):
    mass = Counter()
    for dc, p in min_scores(team).items():
        missed = F(min(20, max(0, dc)), 20) if not alert else F(0)
        for a, b, c in product((0, 1), repeat=3):
            k = a + b + c
            chance = p * missed**k * (1 - missed) ** (3 - k)
            ordinary = int(not c) + int(not (a and b))
            surprised = c + int(a or b)
            for initiative, weight in highest(ordinary, surprised).items():
                mass[k, initiative] += weight * chance
    require(sum(mass.values()) == 1, "initiative mass")
    if not alert:
        require(
            all(sum(v for (k, _), v in mass.items() if k == i) == q for i, q in original.exact(team).items()),
            "other guard DC",
        )
    return mass


@cache
def opportunities(mods, enemy, tie):
    counts = {0: F(1)}
    for mod in mods:
        ahead = F(sum(d + mod > enemy or tie and d + mod == enemy for d in range(1, 21)), 20)
        after = Counter()
        for n, p in counts.items():
            after[n] += p * (1 - ahead)
            after[n + 1] += p * ahead
        counts = after
    return 1 - counts[0], 1 - counts[0] - counts.get(1, F(0))


def examine(side, level, party):
    result = []
    for approach, ix in (("scout", [3]), ("pair", [0, 3]), ("all", [0, 1, 2, 3])):
        front = [party[i] for i in ix]
        for alert in (False, True):
            dist = watch(front, alert)
            for close, tie in product((False, True), repeat=2):
                active = party if close else front
                mods = tuple(p["dx"] for p in active)
                units = [(p, opportunities(mods, en, tie)) for (_, en), p in dist.items()]
                first = sum(p * q[0] for p, q in units)
                backup = sum(p * q[1] for p, q in units)
                rogue = sum(p * opportunities((party[3]["dx"],), en, tie)[0] for (_, en), p in dist.items())
                require(0 <= backup <= first <= 1 and rogue <= first, "risk inversion")
                result.append(
                    {
                        "side": side,
                        "level": level,
                        "approach": approach,
                        "alert": int(alert),
                        "tiePC": int(tie),
                        "support": int(close),
                        "allSurprised": str(sum(p for (k, _), p in dist.items() if k == 3)),
                        "rogueFirst": str(rogue),
                        "anyFirst": str(first),
                        "twoFirst": str(backup),
                    }
                )
    return result


def basis(out):
    return {
        p.name: sha(p.read_bytes()) for p in (out / "evidence.json", Path(__file__), Path(original.__file__))
    }


def report(src, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external")
    trial.public(out)
    codes = load(src, "links")
    require(codes == trial.parent.public()["exit"], "wrong cohort")
    lines = []
    for side, lv in product(("full", "ref"), (1, 2)):
        ver = codes["main" if side == "full" else str(lv)]
        location = src / "programs" / ver
        verify_bundle(location, ver)
        lines.extend(examine(side, lv, setup(location, lv)))
    meta = {
        "rankEligible": False,
        "basis": basis(out),
        "sources": original.inputs(),
        "rule": original.groups.authority(),
        "file": save(out, "sentries", lines),
    }
    (out / "sentry.json").write_text(json.dumps(meta, sort_keys=True, indent=2) + "\n")
    public(out)


def public(out=trial.PUBLIC):
    meta = trial.public(out)
    note = json.loads((out / "sentry.json").read_bytes())
    f, n, h = note["file"]
    require(
        note["rankEligible"] is False
        and note["basis"] == basis(out)
        and note["sources"] == original.inputs()
        and note["rule"] == original.groups.authority()
        and f == "sentries.csv"
        and len(trial.parent.prior.data(out / f)) == n == 96
        and sha((out / f).read_bytes()) == h,
        "unverified post",
    )
    return meta


if __name__ == "__main__":
    report(Path(sys.argv[1]), Path(sys.argv[2]))
