"""Check per-opening mass and compare local outcomes under a deliberately flat control.

All tables here concern opportunities, not complete day scores. The 53-slot plan
reuses independently reconstructed starting choices, never campaign balances.
"""

import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path

from strength.adventure import assessment_scope as bank
from strength.adventure import benefit_review as ledger
from strength.adventure import career_continuity as career
from strength.adventure import lily_awards
from strength.adventure import opening_checks as checks
from strength.adventure import opening_index as idx
from strength.adventure import spire_link as link
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import local_mix as mix
else:
    import local_mix as mix

PUBLIC = ROOT / "docs/work-notes/local-mix-20261226"
PROBES = {
    4: ("hollow", "alone", "together"),
    16: ("spire", "personal", "logged"),
    19: ("guardians", "alone", "together"),
}
REF = ("Ref", "")


def facts():
    link.run()
    lily_awards.audit()
    return {
        "code": {
            Path(m.__file__).name: sha(Path(m.__file__).read_bytes())
            for m in (
                sys.modules[__name__],
                mix,
                career,
                career.celestial,
                idx,
                checks,
                mix.scores,
                ledger,
            )
        },
        "inputs": [
            sha((q / "evidence.json").read_bytes())
            for q in (checks.PUBLIC, bank.PUBLIC, lily_awards.PUBLIC, link.PUBLIC)
        ],
        "rankEligible": False,
    }


def previous():
    lily, spine = (data(q / "history.csv") for q in (lily_awards.PUBLIC, link.PUBLIC))
    require(
        lily[:2090] == spine[:2090] and len(lily) == 2106 and len(spine) == 2098,
        "different previous checks",
    )
    old = lily + spine[2090:]
    require(
        len({x["scope"] for x in old}) == len(old), "duplicate previous comparisons"
    )
    return old


def workload(root):
    require(
        json.loads((root / "manifest.json").read_bytes()) == checks.verify()["raw"],
        "unknown cards",
    )
    tasks = defaultdict(list)
    for row in data(bank.PUBLIC / "selection.csv"):
        lv = int(row["level"])
        target = bank.current.current(lv, row["day"])
        require(
            target.signature == row["definition"] and row["rankEligible"] == "False",
            "stale assignment",
        )
        tasks[lv].append((target, int(row["routes"])))
    changed = Counter()
    result = []
    views = defaultdict(dict)
    lanes = defaultdict(list)
    last = {}
    for name, role, lv, var, fam in idx.records(root):
        if role == "build":
            raw = idx.named_cards.card(root / "cards", name, lv, var)
            require(
                len(fam) == len(fam[0][1]) == 1
                and fam[0][1][0]["proof"] == digest(raw),
                "unverified manuscript",
            )
            fam = [[1, [idx.sheet(career.current(raw), True)]]]
        # A different form of the same character is not an extra career.
        # This source currently has exactly one body per family.
        require(
            all(len(g) == 1 for p, g in fam), "evaluate alternate bodies separately"
        )
        choices = mix.shares((c["proof"], p) for p, (c,) in fam)
        ident = name, var
        if lv in PROBES:
            views[lv][ident] = (role, choices, {c["proof"]: c for _, (c,) in fam})
        if ident == REF:
            continue
        measure = tuple(sorted(q for k, q in choices))
        varied = lv > 1 and measure != last[ident]
        if varied:
            changed["shape"] += 1
            changed["count"] += int(len(measure) != len(last[ident]))
        last[ident] = measure
        result.append(
            {
                "identity": name,
                "variant": var,
                "role": role,
                "level": lv,
                "tasks": len(tasks[lv]),
                "families": len(choices),
                "unequal": measure[0] != measure[-1],
                "changed": varied,
                "smallest": measure[0],
                "largest": measure[-1],
                "digest": digest([[k, str(q)] for k, q in choices]),
                "rankEligible": False,
            }
        )
        lanes[lv].append(result[-1])
    slots = []
    for lv, tlist in tasks.items():
        for target, n in tlist:
            require(n == len(lanes[lv]), "missing route")
            count = sum(v["families"] for v in lanes[lv])
            slots.append(
                {
                    "level": lv,
                    "day": target.key,
                    "roleRoutes": n,
                    "families": count,
                    "unequal": sum(v["unequal"] for v in lanes[lv]),
                    "trialDayShare": target.weight,
                    "sameOpening": digest(
                        [
                            target.signature,
                            [
                                [x["identity"], x["variant"], x["digest"]]
                                for x in lanes[lv]
                            ],
                        ]
                    ),
                    "rankEligible": False,
                }
            )
    require(
        len(result) == 11140
        and len(last) == 569
        and len(slots) == 53
        and sum(q["roleRoutes"] for q in slots) == 29479
        and sum(q["families"] for q in result) == 64309,
        "review roster",
    )
    return result, slots, views, changed


def probe(level, cohort):
    day, tag1, tag2 = PROBES[level]
    earlier = (
        data(link.PUBLIC / "access.csv.gz")
        if level == 16
        else data(checks.PUBLIC / ("level" + str(level) + ".csv.gz"))
    )
    prior = {
        (x["identity" if level == 16 else "name"], x["variant"]): x for x in earlier
    }
    tag = {4: checks.tag4, 19: checks.tag19, 16: link.card}[level]
    lookup = {}

    def project(flat):
        projected = {}
        for ident, (role, weights, cards) in cohort.items():
            q = Counter()
            for h, p in weights:
                view = tag(cards[h])
                lookup[ident, h] = view
                q[view] += F(1, len(weights)) if flat else p
            projected[ident] = q
        return checks.bin_companions(projected)

    groups = project(False), project(True)

    @lru_cache(None)
    def step(team):
        if level == 4:
            return checks.contact(team, False), checks.contact(team, True)
        if level == 19:
            return checks.walk(team, False), checks.walk(team, True)
        test = link.findings(team)
        return F(test[1]), F(test[6])

    @lru_cache(None)
    def chance(user, flat):
        x = y = F()
        for trio, p in groups[flat].items():
            a, b = step((user, *trio))
            x += a * p
            y += b * p
        return x, y

    @lru_cache(None)
    def value(ident, index, flat, all_flat):
        w = cohort[ident][1]
        s = tuple((h, F(1, len(w))) for h, q in w) if flat else w
        table = {
            h: mix.Span.point(chance(lookup[ident, h], all_flat)[index]) for h, p in w
        }
        mean = mix.average(s, table).low
        return (
            mean,
            min(v.low for v in table.values()),
            max(v.high for v in table.values()),
        )

    trials = []
    for i, condition in enumerate((tag1, tag2)):
        ref = value(REF, i, False, False)[0]
        for key, (role, weights, cards) in cohort.items():
            if key == REF:
                continue
            own, low, high = value(key, i, False, False)
            before = prior[key]
            # Read earlier published precision only for cross-checking, never to score.
            rx = (
                float(before[condition]) - float(before[condition + "Delta"])
                if level == 16
                else float(before["ref" + condition.capitalize()])
            )
            require(
                abs(float(own) - float(before[condition])) < 1e-11
                and abs(float(ref) - rx) < 1e-11,
                "unreconciled previous test " + str(key),
            )
            for comparison, subject, other in (
                ("seat", True, False),
                ("trio", False, True),
                ("table", True, True),
            ):
                later = value(REF, i, subject, other)[0]
                end = value(key, i, subject, other)[0]
                require(other or ref == later, "replacement changed")
                scope = f"{level}/local/{condition}/{comparison}"
                row = ledger.flow(
                    scope,
                    key[0],
                    key[1],
                    role,
                    condition,
                    "Ref",
                    (own, end, ref, later),
                    lambda a: (a, a),
                )
                row.update(
                    day=day,
                    controlMode=comparison,
                    nCards=len(weights),
                    minCard=low,
                    maxCard=high,
                    net=own - ref,
                    alternateNet=end - later,
                    flip=(own - ref) * (end - later) < 0,
                )
                trials.append(row)
    return trials


def attribution(cohort, expected):
    """Partition only the effect of changing companion shares. For each trio
    average over all six orders of switching the three teammates' weights.
    The tested seat never changes here.
    """
    from itertools import permutations, product

    def weights(ident, flat):
        r = Counter()
        _, w, cards = cohort[ident]
        for h, p in w:
            r[checks.tag19(cards[h])] += F(1, len(w)) if flat else p
        return tuple(r.items())

    @lru_cache(None)
    def resolve(team):
        return tuple(checks.walk(team, k) for k in (False, True))

    values = {}
    for who in ("Ref", "Rogue", "Bard", "Bard/College of Lore/XPHB", "Cleric"):
        team_weights = weights((who, ""), False)
        for trio in checks.TEAMS:
            values_here = {}
            for mask in range(8):
                bins = [weights((cls, ""), mask >> i & 1) for i, cls in enumerate(trio)]
                a = b = F()
                for row in product(team_weights, *bins):
                    t = tuple(sorted(c for c, p in row))
                    mass = row[0][1] * row[1][1] * row[2][1] * row[3][1]
                    x, y = resolve(t)
                    a += x * mass
                    b += y * mass
                values_here[mask] = (a, b)
            for order in permutations(range(3)):
                mask = 0
                for j in order:
                    after = mask | (1 << j)
                    for situation, (s, t) in enumerate(
                        zip(values_here[mask], values_here[after], strict=True)
                    ):
                        key = (who, trio[j], situation)
                        values[key] = values.get(key, F()) + (t - s) / 1716
                    mask = after
    records = []
    for x in expected:
        if (
            x["day"] != "guardians"
            or x["controlMode"] != "trio"
            or (x["identity"], "Barbarian", 0) not in values
        ):
            continue
        who = x["identity"]
        i = int(x["measure"] == "together")
        check = Counter()
        for cls in sorted({k for t in checks.TEAMS for k in t}):
            a = values[who, cls, i]
            b = values["Ref", cls, i]
            check.update(first=a, base=b)
            records.append(
                {
                    "identity": who,
                    "measure": x["measure"],
                    "companion": cls,
                    "own": a,
                    "ref": b,
                    "net": a - b,
                    "rankEligible": False,
                }
            )
        require(
            (check["first"], check["base"]) == (x["change"], x["referenceChange"]),
            "unexplained effect",
        )
    return records


def summarize(changes):
    for scope in sorted({q["scope"] for q in changes}):
        part = [v for v in changes if v["scope"] == scope]
        order = Counter(v["known"] for v in part)
        row = dict(
            scope=scope, n=len(part), **{label: order[label] for label in ledger.LABELS}
        )
        summary = {
            "scope": scope,
            "n": len(part),
            "spread": sum(v["minCard"] != v["maxCard"] for v in part),
            "changed": sum(v["netChange"] != 0 for v in part),
            "flipped": sum(v["flip"] for v in part),
            "maxSpread": max(v["maxCard"] - v["minCard"] for v in part),
            "maxDelta": max(abs(v["netChange"]) for v in part),
            "rankEligible": False,
        }
        yield row, summary


def produce(root, out):
    require(
        not out.exists()
        and all(not x.resolve().is_relative_to(ROOT.resolve()) for x in (root, out)),
        "use a new external workspace",
    )
    meta = facts()
    routes, slots, views, changed = workload(root)
    checks_ = [x for l, c in views.items() for x in probe(l, c)]
    moves, summary = map(list, zip(*summarize(checks_), strict=True))
    tabs = {
        "families": routes,
        "schedule": slots,
        "differences": checks_,
        "impact": summary,
        "partners": attribution(views[19], checks_),
        "history": previous() + moves,
    }
    out.mkdir()
    meta["counts"] = dict(changed)
    meta["tables"] = [
        save(out, k, v, compress=k in ("families", "differences"))
        for k, v in tabs.items()
    ]
    (out / "evidence.json").write_bytes(encode(meta))
    print(meta["counts"])


def verify():
    v = json.loads((PUBLIC / "evidence.json").read_bytes())
    tables, changed = v.pop("tables"), v.pop("counts")
    require(facts() == v, "unverified inputs")
    rows = {}
    for (file, n, check), (wanted, total) in zip(
        tables,
        (
            ("families.csv.gz", 11140),
            ("schedule.csv", 53),
            ("differences.csv.gz", 9978),
            ("impact.csv", 18),
            ("partners.csv", 104),
            ("history.csv", 2132),
        ),
        strict=True,
    ):
        require(
            file == wanted
            and n == total
            and sha((PUBLIC / file).read_bytes()) == check,
            "wrong content",
        )
        values = data(PUBLIC / file)
        require(len(values) == n, "missing rows")
        rows[file] = values
    require(
        sum(int(x["families"]) for x in rows["schedule.csv"]) == 173323
        and sum(int(x["roleRoutes"]) for x in rows["schedule.csv"]) == 29479
        and changed["shape"] == 1962
        and 0 < changed["count"] <= changed["shape"],
        "changed selection",
    )
    require(rows["history.csv"][:2114] == previous(), "unmatched history")
    return rows


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    else:
        produce(*map(Path, sys.argv[1:]))
