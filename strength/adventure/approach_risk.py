"""A conditional 10th-level approach. No fresh die for each observer.

A successful DC 15 Hide cannot be repeated to beat a hidden observer. The
party knows only its own capabilities at assignment time. A check budget
counts opportunities per traveller, not a reconstructed encounter clock.
"""

from __future__ import annotations
from collections import Counter, defaultdict
from fractions import Fraction as F
from functools import lru_cache
from math import prod
from pathlib import Path
import argparse
import json
import subprocess

from . import (
    field_experiments as field,
    field_report,
    storm_edition,
    storm_cove_edition,
)
from .field_profiles import require
from .decision_trials import table
from .chain_checks import expected, faces
from .school_receipts import ACTORS
from .live_pilot import HERE, ROOT, write, sha
from .validation import digest, encode

BUDGETS = (1, 2, 3, 6, 20)
POSITIONS = ("solo", "rendezvous", "together")
EVIDENCE = ROOT / "docs/work-notes/adventure-policy-evidence/horizon-20261213"


def lane():
    """Recompute the detection point from the declared approach and hearing rule."""
    code = """
    import {layout,walkLeg,lookouts} from './strength/adventure/horizon_map.mjs';
    const coords={},links=[];layout(coords,links);
    const path=['cove',...walkLeg('cove','B6-room')];
    let ft=0;
    const rows=path.map((zone,i)=>{
      if(i)ft+=links.find(e=>e[0]===path[i-1]&&e[1]===zone)[2];
      return {zone,ft,heard:lookouts.pirates.map((p,i)=>[i,Math.hypot(...p.map((v,j)=>v-coords[zone][j]))])
        .filter(x=>zone.startsWith('B6-')&&!zone.endsWith('entry')&&x[1]<=30).map(x=>x[0])};
    });
    console.log(JSON.stringify(rows));
    """
    points = json.loads(
        subprocess.check_output(
            ["node", "--input-type=module", "-e", code], cwd=ROOT, timeout=15
        )
    )
    s = storm_edition.rules()
    w = storm_cove_edition.sources()
    watchers = [
        s[x]["row"]["passive"] for x in ["Pirate"] * 4 + ["Mage"] * 2 + ["Assassin"]
    ]
    early = next(r for r in points if r["zone"] == "B5-lock")
    alert = next(r for r in points if any(watchers[i] >= 15 for i in r["heard"]))
    require(
        w["Raven"]["row"]["passive"] < 15
        and max(watchers) == 16
        and early["ft"] < alert["ft"],
        "changed lane",
    )
    raw = json.loads((ROOT / "5etools-src/data/book/book-xdmg.json").read_bytes())
    group = raw["bookData"][0]["data"][1]["entries"][6]["entries"][5]["entries"][3]
    require(
        digest(group)
        == "a567d3c36be8cae00d7fcae1b1fac38be8a036b8738975f409a2893f97e8ad42",
        "group check changed",
    )
    return dict(
        source=digest(group),
        outer=early,
        contact=alert,
        geometry=digest(points),
        unopposedDashTurns=[
            (d + 59) // 60 for d in [alert["ft"], alert["ft"] - early["ft"]]
        ],
    )


@lru_cache(None)
def chance(skill, n):
    require(
        type(n) is int and n >= 1,
        "positive finite number of eligible opportunities required",
    )
    hide = sum((w for total, w in faces(skill, False) if total >= 15), F(0))
    past = sum((w for total, w in faces(skill, False) if total > 16), F(0))
    ready = 1 - (1 - hide) ** n
    return ready, ready * past / hide if hide else F(0)


@lru_cache(16384)
def chances(party, n):
    # Commit before the hearing check. Do not swap lead after seeing a low
    # successful roll. Others stop at the outer lock in the middle case.
    require(len(party) == 4, "need four people")
    scout = max(range(4), key=lambda i: expected(party[i], False))
    odds = [chance(s, n) for s in party]
    solo = odds[scout][1]
    together = prod(p[1] for p in odds)
    joined = solo * prod(p[0] for i, p in enumerate(odds) if i != scout)
    require(0 <= together <= joined <= solo <= 1, "group probability out of range")
    return solo, joined, together


def analysis(native):
    geometry = lane()
    doc = json.loads(ACTORS.read_bytes())
    (info,) = [r for r in doc["levels"] if r["level"] == 10]
    require(
        info["native"]
        == "1613f723418ded90e27631402b133d90d065c6f18cf794ba44a921f2bcb81660",
        "identity table drift",
    )
    rows = field.read_level(native, info)
    actual = {
        (r["key"], r["variant"], r["f"], r["a"]): r for r in rows if r["key"] != "Ref"
    }
    require(
        len(actual) == info["options"] and all(k[3] == 0 for k in actual),
        "unexpected alternatives",
    )

    def skill(a):
        return field.convert(a)["Stealth"]

    segments = defaultdict(list)
    seen = set()
    for label, ref, peer, slots in field.arrangements(rows):
        require(
            label not in seen
            and [list(x) for x in slots] == info["reference"][label]["slots"],
            "changed teammates",
        )
        seen.add(label)
        team = "mixed" if label == "mixed" else "bard"
        mass = (
            F(1)
            if label == "mixed"
            else sum(F(str(actual["Bard", "same", f, a]["weight"])) for f, a in slots)
        )
        others = tuple(skill(a) for a in [*ref["helpers"], peer["actor"]])
        for n in BUDGETS:
            base = chances((skill(ref["actor"]), *others), n)
            for (key, variant, _, _), r in actual.items():
                party = (skill(r["actor"]), *others)
                w = mass * (F(str(r["weight"])) if r["weight"] is not None else F(1))
                segments[key, variant, team, n].append((w, (*chances(party, n), *base)))
    require(seen == set(info["reference"]), "lost team")
    header = ["key", "variant", "team", "opportunities"] + [
        name + "-" + field for field in ("party", "ref", "gain") for name in POSITIONS
    ]
    lines = [header]
    counts = defaultdict(Counter)
    for key, values in sorted(segments.items()):
        result = field_report.weighted(values)
        changes = [result[i] - result[3 + i] for i in range(3)]
        lines.append([*key, *result, *changes])
        counts[key[2] + "/" + str(key[3])].update(
            n=1,
            soloDown=changes[0] < 0,
            soloUp=changes[0] > 0,
            togetherDown=changes[2] < 0,
            togetherUp=changes[2] > 0,
            opposite=changes[0] * changes[2] < 0,
            altered=changes[0] != changes[2],
            affectedByStandby=changes[0] != changes[1],
        )
    require(
        len(segments) == len({k[:2] for k in actual}) * len(BUDGETS) * 2,
        "incomplete table",
    )
    data = table(lines)
    result = dict(
        native=info["native"],
        rankEligible=False,
        positions=POSITIONS,
        opportunities=BUDGETS,
        geometry=geometry,
        counts=counts,
        table=sha(data),
        program={
            p.name: sha(p.read_bytes())
            for p in [
                Path(__file__),
                HERE / "horizon_map.mjs",
                HERE / "chain_checks.py",
            ]
        },
    )
    return data, result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("native", type=Path)
    p.add_argument("work", type=Path)
    a = p.parse_args()
    require(not a.work.exists(), "new output required")
    data, report = analysis(a.native)
    write(a.work / "watch.csv", data)
    write(a.work / "watch.json", encode(report))
