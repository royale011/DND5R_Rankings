"""Keep every same-level menu choice on the same starting parties before averaging."""

import json
import sys
from bisect import bisect_left
from collections import Counter, defaultdict
from fractions import Fraction as F
from functools import cache
from itertools import product
from pathlib import Path

from strength.adventure import benefit_review as ledger
from strength.adventure import grid_policy as grid
from strength.adventure import lily_people, lily_rest, lily_woodwork, local_mix
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.outpost_audit import roll
from strength.adventure.validation import encode

if __package__:
    from . import lily_deal as trial
else:
    import lily_deal as trial

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/lily-shares-20261227"
FIELDS = (
    "entered",
    "cleared",
    "first",
    "full",
    "freed",
    "equal",
    "lost",
    "dead",
    "down",
    "slots",
    "spent",
    "tries",
)
FLAGS = ("differ", "spread", "entered", "freed", "casualty", "spending")


def meta():
    lily_woodwork.verify()
    return {
        "rankEligible": False,
        "opening": lily_rest.run(),
        "previous": sha((lily_woodwork.PUBLIC / "evidence.json").read_bytes()),
        "modules": {
            p.name: sha(p.read_bytes())
            for p in (Path(__file__), Path(trial.__file__), HERE / "lily_deal.mjs")
        },
    }


def valid(v, n):
    require(
        set(v) == {"n", *FIELDS}
        and v["n"] == n
        and all(type(z) is int and z >= 0 for z in v.values()),
        "absent result",
    )
    require(
        n >= v["entered"] >= v["cleared"] >= v["first"] >= v["full"] >= v["freed"]
        and v["tries"] <= 3 * n
        and v["down"] <= v["entered"]
        and v["dead"] <= 4 * v["entered"],
        "broken totals",
    )
    # first three sheltered. Door at T11 is checked separately for the fourth.
    require(
        48 * v["freed"] <= v["equal"] <= 48 * n
        and v["lost"] * 3 == v["equal"] + 96 * v["first"],
        "wrong payment",
    )


def load(people, work):
    require(
        sha((people / "party.json").read_bytes()) == lily_rest.run(), "unknown cards"
    )
    members = lily_people.load(people)
    rows = {}
    rotations = defaultdict(set)
    picks = {}
    for p in sorted(work.glob("*.part")):
        for item in json.loads(p.read_bytes()):
            i, m, b = item["i"], item["mode"], item["wave"]
            key = i, m, b
            require(key not in rows and i >= 0, "duplicate party")
            rotations[b].add(item["pairing"])
            group = members[i][3]
            observed = item["choices"]
            require(
                len(group) == len(observed) and sum(z["used"] for z in observed) == 286,
                "missing sample",
            )
            for (weight, card), v in zip(group, observed, strict=True):
                require((weight, card["proof"]) == (v["p"], v["key"]), "drifted sheet")
                valid(v["all"], 286)
                valid(v["selected"], v["used"])
                require(
                    all(x <= v["all"][k] for k, x in v["selected"].items()),
                    "selection outside tested set",
                )
                require(
                    picks.setdefault((i, b, v["key"]), v["used"]) == v["used"],
                    "different picks by grid",
                )
            require(
                0 <= item["differ"] <= 286
                and item["differ"] <= item["spread"] <= 48 * item["differ"]
                and all(0 <= item[t] <= 286 for t in FLAGS[2:]),
                "changed episode",
            )
            if len(group) == 1:
                require(
                    not any(item[k] for k in FLAGS)
                    and observed[0]["all"] == observed[0]["selected"],
                    "false variation",
                )
            rows[key] = item
    require(
        set(rows) == set(product(range(570), grid.MODES, (1, 2)))
        and set(rotations) == {1, 2}
        and all(len(x) == 1 for x in rotations.values())
        and rotations[1] != rotations[2],
        "incomplete trios or mixed origins",
    )
    return members, rows


def label(i, m, b, members):
    key, variant, category, _ = members[i]
    return {
        "i": i,
        "identity": key,
        "variant": variant,
        "category": category,
        "mode": m,
        "batch": b,
    }


def combine(group, n):
    shares = local_mix.shares((v["key"], F(v["p"])) for v in group)
    require(len(shares) == len(group), "duplicate proof")
    exact = {}
    raw = {}
    by_card = []
    for entry in group:
        v = entry["all"]
        exact[entry["key"]] = local_mix.Span.point(F(v["equal"], 48 * n))
        by_card.append(F(v["equal"], 48 * n))
    raw["declared"] = local_mix.average(shares, exact).low
    raw["sampled"] = F(sum(t["selected"]["equal"] for t in group), 48 * n)
    raw["uniform"] = sum(by_card) / len(by_card)
    raw["lowCard"] = min(by_card)
    raw["highCard"] = max(by_card)
    raw["missingShare"] = sum((F(v["p"]) for v in group if not v["used"]), F())
    raw["missed"] = sum(not v["used"] for v in group)
    for key in ("entered", "freed", "dead", "down", "slots", "spent"):
        raw[key + "Mean"] = sum(F(q["p"]) * q["all"][key] for q in group) / n
    require(raw["lowCard"] <= raw["declared"] <= raw["highCard"], "invalid average")
    return raw


@cache
def marked(batch, count, seed):
    require(batch in (1, 2) and count in (1, 16), "opening series")
    return sorted(
        roll(seed + batch * 100000 + t * 1000 + j, 100000000, "lily", "start", 0) - 1
        for j in range(286)
        for t in range(count)
    )


def frequencies(group, batch, count, seed=53000000):
    entries = marked(batch, count, seed)
    total = F()
    left = 0
    used = []
    for q in group:
        total += F(q["p"])
        right = bisect_left(entries, int(total * 100000000 + F(1, 2)))
        used.append(right - left)
        left = right
    require(total == 1 and sum(used) == len(entries), "missing mass")
    return used


def tables(people, work):
    members, rows = load(people, work)
    (ref,) = [i for i, v in enumerate(members) if v[0] == "Ref"]
    cards = []
    combined = {}
    for i, m in product(range(len(members)), grid.MODES):
        arms = []
        for b in (1, 2):
            item = rows[i, m, b]
            group = item["choices"]
            arms.append(group)
            require(
                frequencies(group, b, 1) == [v["used"] for v in group],
                "different sampled draw",
            )
            for q, previous in zip(group, frequencies(group, b, 16), strict=True):
                cards.append(
                    dict(
                        **label(i, m, b, members),
                        proof=q["key"],
                        share=q["p"],
                        draws=q["used"],
                        priorDraws=previous,
                        matched=item["pairing"],
                        **q["all"],
                        **{"drawn" + k: x for k, x in q["selected"].items()},
                        rankEligible=False,
                    )
                )
        both = []
        for x, y in zip(*arms, strict=True):
            z = {"key": x["key"], "p": x["p"], "used": x["used"] + y["used"]}
            for k in ("all", "selected"):
                z[k] = {f: v + y[k][f] for f, v in x[k].items()}
            both.append(z)
        for b, part in zip((1, 2, 0), [*arms, both], strict=True):
            n = 286 if b else 572
            z = combine(part, n)
            for field in FLAGS:
                z[field + "Varies"] = sum(
                    rows[i, m, v][field] for v in ((b,) if b else (1, 2))
                )
            combined[i, m, b] = dict(
                **label(i, m, b, members), n=n, menus=len(part), **z, rankEligible=False
            )
    out = []
    for (i, m, b), row in sorted(combined.items()):
        for k in ("declared", "sampled", "uniform", "lowCard", "highCard"):
            row[k + "Net"] = row[k] - combined[ref, m, b]["declared"]
        if not b:
            for field in ("sampled", "declared", "uniform", "enteredMean", "freedMean"):
                require(
                    2 * row[field] == sum(combined[i, m, j][field] for j in (1, 2)),
                    "pooled units",
                )
        out.append(row)
    hist = data(lily_woodwork.PUBLIC / "history.csv")
    require(len(hist) == 2797, "missing prior record")
    changes = []
    for m, other in product(grid.MODES, ("sampled", "uniform")):
        base = combined[ref, m, 0]
        scope = f"5/openings/{m}/{other}/declared"
        stats = Counter()
        for i in range(len(members)):
            if i == ref:
                continue
            z = combined[i, m, 0]
            values = [z[other], z["declared"], base[other], base["declared"]]
            effect = ledger.flow(
                scope,
                z["identity"],
                z["variant"],
                z["category"],
                "equal",
                "Ref",
                values,
                lambda a: (a, a),
            )
            stats[effect["known"]] += 1
            changes.append(effect)
        hist.append(
            dict(
                scope=scope,
                n=sum(stats.values()),
                **{k: stats[k] for k in ledger.LABELS},
            )
        )
    return {"cards": cards, "teams": out, "effects": changes, "history": hist}


DETAIL = (0, 305, 337, 376, 417, 463, 505, 509)


def reproduce(people, work, wide, seed):
    first = seed == 53000000
    from strength.adventure import lily_effects, lily_foresight

    members = lily_people.load(people)
    previous = {}
    for item in data(lily_effects.PUBLIC / "rescue.csv.gz"):
        if item["entry"] == "team3" and item["policy"] == "cooperate":
            previous[item["identity"], item["mode"], int(item["batch"])] = item
    for item in data(lily_foresight.PUBLIC / "readings.csv.gz"):
        if item["entry"] == "team3" and item["use"] == "guard":
            previous[item["identity"], item["mode"], int(item["wave"])] = {
                **item,
                "fourth": item["full"],
                "spells": item["spentLevels"],
            }
    original = {
        (v["i"], v["mode"], v["wave"]): v
        for f in work.glob("*.part")
        for v in json.loads(f.read_bytes())
        if v["i"] in DETAIL
    }
    cells = {}
    starts = defaultdict(set)
    for f in wide.glob("*.part"):
        j = int(f.stem.split("-")[-1])
        for v in json.loads(f.read_bytes()):
            k = v["i"], v["mode"], v["wave"]
            require(
                (*k, j) not in cells and (not first or j or original[k] == v),
                "changed initial arm",
            )
            starts[j, v["wave"]].add(v["pairing"])
            cells[*k, j] = v
    require(
        set(cells) == set(product(DETAIL, grid.MODES, (1, 2), range(16)))
        and all(len(s) == 1 for s in starts.values())
        and len(set.union(*starts.values())) == 32,
        "unmatched opening",
    )
    extra = []
    breakdown = []
    for m, b in product(grid.MODES, (1, 2, 0)):
        arms = {}
        for i in DETAIL:
            facts = label(i, m, b, members)
            series = [
                cells[i, m, x, j] for x in ((b,) if b else (1, 2)) for j in range(16)
            ]
            n = 286 * len(series)
            control = previous[members[i][0], m, b]
            combos = []
            for p, (w, c) in enumerate(members[i][3]):
                sub = [z["choices"][p] for z in series]
                require(
                    all(e["key"] == c["proof"] and e["p"] == w for e in sub),
                    "changed choice",
                )
                z = {"key": c["proof"], "p": w, "used": sum(x["used"] for x in sub)}
                for key in ("all", "selected"):
                    z[key] = {f: sum(x[key][f] for x in sub) for f in (*FIELDS, "n")}
                    valid(z[key], n if key == "all" else z["used"])
                combos.append(z)
                breakdown.append(
                    dict(
                        **facts,
                        proof=z["key"],
                        share=w,
                        draws=z["used"],
                        **z["all"],
                        **{"drawn" + t: x for t, x in z["selected"].items()},
                        rankEligible=False,
                    )
                )
            if b:
                require(
                    frequencies(combos, b, 16, seed) == [e["used"] for e in combos],
                    "unmatched draws",
                )
            for f in (
                "entered",
                "freed",
                "full",
                "first",
                "spent",
                "dead",
                "equal",
                "lost",
            ):
                require(
                    not first
                    or sum(e["selected"][f] for e in combos)
                    == int(control[{"full": "fourth", "spent": "spells"}.get(f, f)]),
                    "earlier observations disagree " + str((i, m, b, f)),
                )
            arms[i] = dict(
                **facts,
                n=n,
                **combine(combos, n),
                **{t + "Varies": sum(s[t] for s in series) for t in FLAGS},
                rankEligible=False,
            )
        for i, v in arms.items():
            for k in ("declared", "sampled", "uniform", "lowCard", "highCard"):
                v[k + "Net"] = v[k] - arms[337]["declared"]
            extra.append(v)
    blocks = []
    for m, b, j in product(grid.MODES, (1, 2), range(16)):
        q = {i: combine(cells[i, m, b, j]["choices"], 286) for i in DETAIL}
        for i, t in q.items():
            field = cells[i, m, b, j]
            require(
                field["pairing"] not in {x["pairing"] for x in original.values()}
                or (first and j == 0),
                "repeated holdout",
            )
            blocks.append(
                dict(
                    **label(i, m, b, members),
                    id=j,
                    series=seed,
                    matched=field["pairing"],
                    **t,
                    net=t["declared"] - q[337]["declared"],
                    rankEligible=False,
                )
            )
    return extra, breakdown, blocks


def build(people, work, wide, fresh, out):
    require(
        not out.exists()
        and not any(
            p.resolve().is_relative_to(ROOT.resolve())
            for p in (people, work, wide, fresh, out)
        ),
        "new external paths",
    )
    outputs = tables(people, work)
    outputs["repeat"], outputs["details"], a = reproduce(people, work, wide, 53000000)
    outputs["confirm"], outputs["independent"], b = reproduce(
        people, work, fresh, 56000000
    )
    require(
        {q["matched"] for q in a}.isdisjoint(q["matched"] for q in b),
        "duplicate starts",
    )
    outputs["blocks"] = a + b
    proof = meta()
    out.mkdir()
    proof["tables"] = [
        save(out, k, v, compress=k != "history") for k, v in outputs.items()
    ]
    (out / "evidence.json").write_bytes(encode(proof))
    print([len(v) for v in outputs.values()])


def verify():
    proof = json.loads((PUBLIC / "evidence.json").read_bytes())
    items = proof.pop("tables")
    require(
        proof == meta()
        and [(p, n) for p, n, h in items]
        == [
            ("cards.csv.gz", 9112),
            ("teams.csv.gz", 3420),
            ("effects.csv.gz", 2276),
            ("history.csv", 2801),
            ("repeat.csv.gz", 48),
            ("details.csv.gz", 318),
            ("confirm.csv.gz", 48),
            ("independent.csv.gz", 318),
            ("blocks.csv.gz", 1024),
        ],
        "unexpected coverage",
    )
    for name, n, h in items:
        require(
            sha((PUBLIC / name).read_bytes()) == h and len(data(PUBLIC / name)) == n,
            "unverified data",
        )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    else:
        people, volume, doses, work, out = map(Path, sys.argv[1:6])
        trial.run(people, volume, doses, work, int(sys.argv[6]))
        wide = work / "followup"
        trial.run(people, volume, doses, wide, int(sys.argv[6]), focus=DETAIL, sets=16)
        fresh = work / "independent"
        trial.run(
            people,
            volume,
            doses,
            fresh,
            int(sys.argv[6]),
            focus=DETAIL,
            sets=16,
            seed=56000000,
        )
        build(people, work, wide, fresh, out)
