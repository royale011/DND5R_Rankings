"""One attempt at a real entrance. Conditional checks, not an imputed party history."""

import json
import lzma
import subprocess
import sys
from collections import Counter
from fractions import Fraction as F
from functools import cache
from itertools import pairwise, product
from math import prod
from pathlib import Path

import paired
from project import avg, csv_bytes, dec

from strength.adventure import current_openings as active
from strength.adventure import local_mix
from strength.adventure import scout_groups as sg
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.function.named_loadout import SKILLS
from strength.storage import ROOT, checksum

SOURCES = {
    "mountain_turns": "8a6c0376479c06d57102fd5d42967db5e4a1d11a8c40b510c4412c17575fb68b",
    "doomvault": "c84835b15bb4f205c4beaa276ace892d635bb9acda7bac0d2af539e30c6b8837",
    "keyed_gates": "aa1f3c80302e45ed8f807b3934e4a5fce582ea3cd41b68dd083a149af13e58f9",
}
SITES = ((3, 20, False), (9, 15, False), (9, 15, True))


def check_source():
    for file, stamp in SOURCES.items():
        require(
            checksum(ROOT / f"strength/adventure/{file}.mjs") == stamp, "action changed"
        )
    path = Path(__file__).with_name("eligibility.mjs")
    run = subprocess.run(
        ["node", str(path), str(ROOT / "strength/adventure/keyed_gates.mjs")],
        check=True,
        capture_output=True,
    )
    return json.loads(run.stdout)


def part(c, lv):
    if lv == 3:
        return c["stat"][0], 1
    require(lv == 9, "wrong gate")
    require(
        not any(
            row[0] == "skillfloor" and not row[-1] and "Arcana" in row[2]
            for row in c["traits"]
        ),
        "review additional floor",
    )
    return c["skill"][SKILLS.index("Arcana")], 10 if c["rogue"] >= 7 and "Arcana" in c[
        "trained"
    ] else 1


@cache
def prob(form, dc, adv):
    mod, floor = form
    hit = sum(max(d, floor) + mod >= dc for d in range(1, 21))
    q = 1 - (1 - F(hit, 20)) ** (1 + int(adv))
    enumeration = [
        max(floor, *faces) + mod >= dc
        for faces in product(range(1, 21), repeat=1 + int(adv))
    ]
    require(F(sum(enumeration), len(enumeration)) == q, "missed die")
    return q


def rates(dist, dc, adv):
    rows = Counter()
    for form, mass in dist:
        rows[prob(form, dc, adv)] += mass
    require(
        all(m > 0 for m in rows.values()) and sum(rows.values()) == 1,
        "unverified opportunity mass",
    )
    return tuple(sorted(rows.items()))


def team(distributions):
    # An independent Direct enumeration is the check on the cumulative formula.
    @cache
    def exact(inputs):
        return sum(
            max(v[0] for v in group) * prod(v[1] for v in group)
            for group in product(*inputs)
        )

    @cache
    def cdf(rows, q):
        return sum(w for rate, w in rows if rate <= q)

    @cache
    def compressed(inputs):
        grid = sorted(set([F(0)] + [v for row in inputs for v, w in row]))
        ret = sum(
            (y - x) * (1 - prod(cdf(row, x) for row in inputs))
            for x, y in pairwise(grid)
        )
        require(ret == exact(inputs), "changed skill delivery")
        return ret

    trios = sg.watch_cycle.sequence(sg.watch_cycle.BATCHES[0])
    require(len(set(trios)) == len(trios) == 286, "incomplete rotation")

    @cache
    def run(row):
        return tuple(
            compressed(tuple(sorted([row, *(distributions[k] for k in trio)])))
            for trio in trios
        )

    return trios, run


def draw(path, ix, lv):
    card = paired.read(path / f"packets/{ix:02}-{lv:02}.gz")
    raw = card["spec"]
    rows = Counter()
    for (key,), mass in raw["families"]["candidate"][0][0]:
        body = raw["profiles"][key]
        m = part(
            {
                "stat": body["stat"],
                "skill": body["skills"],
                "traits": body["skillTraits"],
                "trained": body["trained"],
                "rogue": lv if body["cls"] == "Rogue" else 0,
            },
            lv,
        )
        rows[m] += local_mix.published(mass)
    require(sum(rows.values()) == 1, "build weights")
    return card["name"], tuple(sorted(rows.items()))


def samples(source, folder, positions=None):
    r = []
    full = []
    door = check_source()
    for lv, dc, adv in SITES:
        actors = {}
        wanted = set(sg.watch_cycle.teams.CLASSES) | {"Ref", *paired.SUBJECTS}
        for name, role, level, variant, group in active.records(source, lv):
            if variant or name not in wanted:
                continue
            dist = Counter()
            for mass, (card,) in group:
                dist[part(card, lv)] += local_mix.published(mass)
            actors[name] = tuple(sorted(dist.items()))
        require(wanted == set(actors), "incomplete role")
        trios, run = team({k: rates(v, dc, adv) for k, v in actors.items()})
        reference = run(rates(actors["Ref"], dc, adv))
        for ix in range(16) if positions is None else positions:
            if positions is None:
                name, ordinary = draw(folder / "base", ix, lv)
                require(ordinary == actors[name], "disagrees with approved start")
                choices = Counter()
                for arm, m in paired.packs(folder, ix).items():
                    key, raw = draw(folder / arm, ix, lv)
                    require(name == key, "unexpected participant")
                    for form, w in raw:
                        choices[form] += F(str(m)) * w
                own = tuple(sorted(choices.items()))
            else:
                name, own = draw(folder, ix, lv)
            chances = rates(own, dc, adv)
            player = sum(r * w for r, w in chances)
            actual = run(chances)
            differences = [x - y for x, y in zip(actual, reference, strict=True)]
            r.append(
                {
                    "身份": name,
                    "题位": "1E" if lv == 3 else "2E",
                    "等级": lv,
                    "优势": adv,
                    "本人百分比": dec(100 * player),
                    "轮换队百分比": dec(100 * avg(actual)),
                    "普通替补队百分比": dec(100 * avg(reference)),
                    "净增百分点": dec(100 * avg(differences)),
                    "增加": sum(x > 0 for x in differences),
                    "持平": differences.count(0),
                    "下降": sum(x < 0 for x in differences),
                    "rankEligible": False,
                }
            )
            full.append(
                {
                    "key": name,
                    "level": lv,
                    "dc": dc,
                    "adv": adv,
                    "alone": str(player),
                    "gaps": list(map(str, differences)),
                    "control": list(map(str, reference)),
                }
            )
    return r, {
        "order": trios,
        "records": full,
        "requirements": door,
        "pins": SOURCES,
        "rankEligible": False,
    }


def save(root, folder, out, positions=None):
    r, proof = samples(root, folder, positions)
    (out / "entry.csv").write_bytes(csv_bytes(r))
    (out / "entry.json.xz").write_bytes(lzma.compress(encode(proof)))
    print(len(r), "validated")


if __name__ == "__main__":
    save(*map(Path, sys.argv[1:]))
