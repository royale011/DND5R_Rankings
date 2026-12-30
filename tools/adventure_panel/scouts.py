"""One verified scouting opportunity, including all 286 trios. No combat or spell claims."""

import lzma
import sys
from collections import Counter
from fractions import Fraction as F
from functools import cache
from math import prod
from pathlib import Path

import paired as pa
import project as pj

from strength.adventure import local_mix
from strength.adventure import scout_groups as sg
from strength.adventure import scout_pruning as sp
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.function.named_loadout import SKILLS


def inputs(path, who):
    row = pa.read(path / "packets" / f"{who:02}-11.gz")
    q = row["spec"]
    readings = []
    for seat in ("candidate", "reference", "bard"):
        forms = Counter()
        for (index,), mass in q["families"][seat][0][0]:
            raw = q["profiles"][index]
            form = tuple(
                (
                    raw["skills"][SKILLS.index(name)],
                    raw["cls"] == "Rogue" and name in raw["trained"],
                )
                for name in sg.FIELDS
            )
            forms[form] += local_mix.published(mass)
        require(sum(forms.values()) == 1, "unverified weights")
        readings.append(tuple(sorted(forms.items())))
    return row["name"], readings


def checks(source, roster):
    current, _roles, _ = sg.project(source)
    panels = sg.companions(current)
    options = sg.watch_cycle.sequence(sg.watch_cycle.BATCHES[0])
    require(len(set(options)) == len(panels) == 286, "incomplete team set")
    first = roster[0][1][1]
    require(first == current["Ref", ""], "different comparison")
    reserve = first[0][0]
    # At level 11 PB=4. Read the existing unmodified placeholder and the
    # corrected skill profiles. This is a first-attempt, skill-only contrast.
    require(reserve == ((2, False),) * 3, "different inherited skills")
    for old in (True, False):
        guard = reserve if old else ((2, False), (1, False), (0, False))
        guide = (
            ((6, False), (6, False), (2, False))
            if old
            else ((7, False), (6, False), (1, False))
        )
        for team, rear in [("mixed", first), ("bard", roster[0][1][2])]:
            panels[team, old] = tuple(((guard, guide, body), w) for body, w in rear)

    @cache
    def score(own, cluster):
        # Recompute the uncompressed result independently, even for lost ties.
        full = sum(
            w * sg.team(tuple(sorted((*group, own)))) for group, w in panels[cluster]
        )
        compact = sp.score(table[cluster], own)
        require(full == compact, "changed assignment or die")
        return full

    table = {k: sp.table(x) for k, x in panels.items()}

    @cache
    def play(distribution, cluster):
        return sum(w * score(own, cluster) for own, w in distribution)

    out = []
    details = {}
    for name, (forms, ref, bard) in roster:
        require(ref == first and bard == roster[0][1][2], "changed peers")

        by = [play(forms, g) - play(ref, g) for g in options]

        def fixed(team, old, forms=forms, ref=ref):
            return play(forms, (team, old)) - play(ref, (team, old))

        details[name] = list(map(str, by))
        out.append(
            {
                "身份": name,
                "单人四项全过": pj.dec(
                    100 * sum(w * prod(sg.tests(k)) for k, w in forms)
                ),
                "原混合": pj.dec(100 * fixed("mixed", True)),
                "原诗人": pj.dec(100 * fixed("bard", True)),
                "修正混合": pj.dec(100 * fixed("mixed", False)),
                "修正诗人": pj.dec(100 * fixed("bard", False)),
                "轮换净增": pj.dec(100 * pj.avg(by)),
                "负": sum(v < 0 for v in by),
                "零": sum(v == 0 for v in by),
                "正": sum(v > 0 for v in by),
                "新卡与旧卡同三项": (current.get((name, "")) == forms)
                if (name, "") in current
                else "",
                "rankEligible": False,
            }
        )
    return out, {"teams": options, "net": details, "rankEligible": False}


def weighted(folder):
    cases = []
    for i in range(16):
        mass = pa.packs(folder, i)
        pool = Counter()
        name, (_v, ref, bard) = inputs(folder / "base", i)
        for arm, w in mass.items():
            subject, (dist, sub, fixed) = inputs(folder / arm, i)
            require(
                subject == name and (sub, fixed) == (ref, bard), "acting party changed"
            )
            for p, s in dist:
                pool[p] += F(str(w)) * s
        require(sum(pool.values()) == 1, "truncated build share")
        cases.append((name, [tuple(sorted(pool.items())), ref, bard]))
    return cases


if __name__ == "__main__":
    folder, source, target = map(Path, sys.argv[1:])
    base = [inputs(folder / "base", i) for i in range(16)]
    canonical = {n: v[0] for n, v in base}
    reference, _, _ = sg.project(source)
    require(
        all(reference[k, ""] == v for k, v in canonical.items()), "different openings"
    )
    rows, proof = checks(source, weighted(folder))
    original, _ = checks(source, base)
    for a, b in zip(rows, original, strict=True):
        a["原日程基础配法单独轮换"] = b["轮换净增"]
    (target / "scouts.csv").write_bytes(pj.csv_bytes(rows))
    (target / "scouts.json.xz").write_bytes(lzma.compress(encode(proof)))
    print(len(rows), "ready")
