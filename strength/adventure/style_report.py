"""Two predeclared styles, two fresh rotations and the same ordinary reserve.
This is a test of contribution estimates, not a career score.
"""

import json
import lzma
import sys
from collections import Counter
from fractions import Fraction as F
from itertools import combinations, product
from pathlib import Path

from strength.adventure import ability_review, spear_results
from strength.adventure import assignment_entry as entry
from strength.adventure import choice_balance as old
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import matched_styles as compared
    from . import style_readback as read
else:
    import matched_styles as compared
    import style_readback as read

study = read.study
run = read.run
PUBLIC = ROOT / "docs/work-notes/style-check-20261226"
GROUPS = read.CLASSES
SHARES = (F(1, 4), F(1, 2), F(3, 4))
SCALE = 12 * study.N


def history(name):
    # Local route keys bind the projection actually played, not a complete level 1-20 history.
    return {
        k: digest(
            [
                13,
                run.NAMES[name],
                k,
                "Sap",
                run.blade.stamp() if k == "archer" else run.close.purchase(),
            ]
        )
        for k in read.ROLES
    }


def sample(totals, labels, g, b, exit, n, tag, role, *, high=False):
    rows = []
    for loc, rep, mass in (("road", n, 12 * n), (exit, 1, 1)):
        own = totals[g, b, role, tag, loc, rep]
        ref = totals[g, b, "reserve", "off", loc, rep]
        size = own["starts"]
        require(
            ref["starts"] == size == (572 if b == "all" else 286), "different exposure"
        )
        rows.append(
            (
                F(own["upper" if high else "lower"], mass * size),
                F(ref["lower"], mass * size),
            )
        )
    return compared.Input(labels[b], tag, role, g, exit, n, tuple(rows))


def jackknife(trios, g, loc, left, right, point):
    # Remove both appearances of one trio; keep the two styles and missions matched.
    diff = []
    for team in {key[0] for key in trios}:

        def units(name, team=team):
            total = 0
            for p in read.ROLES:
                a = trios[team, g, p, name, "road"]
                b = trios[team, g, p, name, loc]
                require(a["starts"] == b["starts"] == 2, "incomplete team")
                total += a["lower"] + SCALE * b["lower"]
            return total

        diff.append(units(left) - units(right))
    combined = sum(diff)
    require(
        len(diff) == 286 and F(combined, 4 * SCALE * 572) == point,
        "not aligned by trio",
    )
    return {
        "dropLow": F(combined - max(diff), 4 * SCALE * 570),
        "dropHigh": F(combined - min(diff), 4 * SCALE * 570),
        "dropSwitches": sum(1 for t in diff if combined * (combined - t) < 0),
        "dropTies": diff.count(combined),
    }


def matchup(context, models, tops, left, right, trios):
    regular = F(1, 2)
    a, b = models[left, regular], models[right, regular]
    d = compared.compare(a, b)
    x, y = d.by_role
    low = a.rate.point - tops[right].rate.point
    high = tops[left].rate.point - b.rate.point
    require(low <= d.averaged <= high, "missing pending state")
    part = context | {
        "left": left,
        "right": right,
        "point": d.averaged,
        "archer": x,
        "front": y,
        "matchedFlip": int(d.switched),
        "unmatchedLow": d.independent[0],
        "unmatchedHigh": d.independent[1],
        "unmatchedFlip": int(d.independent[0] < 0 < d.independent[1]),
        "frontQuarter": compared.compare(
            models[left, SHARES[0]], models[right, SHARES[0]]
        ).averaged,
        "frontThreeQuarters": compared.compare(
            models[left, SHARES[-1]], models[right, SHARES[-1]]
        ).averaged,
        "threshold": d.threshold if d.switched else "",
        "broadLow": low,
        "broadHigh": high,
        "dropLow": "",
        "dropHigh": "",
        "dropSwitches": "",
        "dropTies": "",
        "rankEligible": False,
    }
    require(
        part["frontQuarter"] == (3 * x + y) / 4
        and part["frontThreeQuarters"] == (x + 3 * y) / 4,
        "bad interpolation",
    )
    if context["batch"] == "all" and context["repeat"] == study.N:
        part.update(
            jackknife(trios, context["grid"], context["exit"], left, right, d.averaged)
        )
    return part


def ref_effect(result, hist, source):
    # Copying one spell selection or label must not increase its vote.
    fake = old.Schedule(
        [old.Route(p, (p,), key) for p, key in hist.items()]
        + [old.Route("alias", ("front",), hist["front"])]
    )
    obs = [v for row in source for v in row.cells()]
    obs.extend(
        old.Cell("alias", v.job, v.environment, v.party, v.replacement)
        for v in list(obs)
        if v.path == "front"
    )
    require(fake.score(obs, compared.JOBS) == result.rate, "extra vote")
    return compared.alternatives(result)


def summarize(totals, trios, labels, *, routes=history):
    reports = []
    pairs = []
    profiles = {name: routes(name) for name in GROUPS}
    for g, b, exit, n in product(
        study.GRIDS, read.BATCHES, study.paired.STYLES, read.RANGE
    ):
        context = {"grid": g, "batch": b, "exit": exit, "repeat": n}
        models = {}
        tops = {}
        for name in GROUPS:
            rows = [
                sample(totals, labels, g, b, exit, n, name, style)
                for style in read.ROLES
            ]
            upper = [
                sample(totals, labels, g, b, exit, n, name, style, high=True)
                for style in read.ROLES
            ]
            for w in SHARES:
                models[name, w] = compared.score(rows, profiles[name], w)
            center = models[name, F(1, 2)]
            tops[name] = compared.score(upper, profiles[name])
            gap = ref_effect(center, profiles[name], rows)
            reports.append(
                context
                | {
                    "name": name,
                    "identity": run.NAMES[name],
                    "point": center.rate.point,
                    **dict(center.rate.means),
                    "styleMin": center.rate.low,
                    "styleMax": center.rate.high,
                    "frontQuarter": models[name, F(1, 4)].rate.point,
                    "frontThreeQuarters": models[name, F(3, 4)].rate.point,
                    "splicedExcess": gap,
                    "rankEligible": False,
                }
            )
        for earlier, later in combinations(GROUPS, 2):
            pairs.append(matchup(context, models, tops, later, earlier, trios))
    rows = []
    fields = (
        "first",
        "losses",
        "unresolved",
        "arrived",
        "finish",
        "active",
        "lower",
        "upper",
        *study.FIELDS,
    )
    for (g, b, style, tag, job, n), t in sorted(totals.items()):
        rows.append(
            {
                "grid": g,
                "batch": b,
                "style": style,
                "name": tag,
                "job": job,
                "repeat": n,
                "starts": t["starts"],
                "denominator": t["starts"] * n * (12 if job == "road" else 1),
                **{k: t.get(k, "") for k in fields},
                "rankEligible": False,
            }
        )
    return {"outcomes": rows, "styles": reports, "pairs": pairs}


def door(rows, title):
    s = Counter()
    for pair in rows:
        a, b = entry.outcomes(pair)
        s.update(
            pairs=1,
            engine=a["engine"],
            teleported=int(a["arrived"] != b["arrived"]),
            different=int(a["delivered"] != b["delivered"]),
        )
    return {"group": title, **s, "rankEligible": False}


def historical():
    with lzma.open(study.PRIOR[1]) as rows:
        next(rows)
        out = [
            door(
                (
                    pair
                    for row in rows
                    for _, _, _, modes in json.loads(row)[2]
                    for pair in modes
                ),
                "earlier",
            )
        ]
    with lzma.open(ability_review.PUBLIC / study.OPEN) as rows:
        out.append(
            door(
                (a[3] for row in rows for cls in json.loads(row)[2] for a in cls[4]),
                "off-and-on",
            )
        )
    for tag, path in (
        ("sword", ability_review.PUBLIC / ability_review.swords.FIRST),
        ("spear", spear_results.PUBLIC / spear_results.TAPE),
    ):
        with lzma.open(path) as rows:
            out.append(
                door(
                    (
                        cell[1]
                        for line in rows
                        for _, samples in json.loads(line)[3]
                        for cell in samples
                    ),
                    tag,
                )
            )
    return out


def verify_modes(folder):
    # Inspect the receipts themselves, including deliveries by walking.
    rows = historical()
    differences = []

    def latest(series):
        for case in series:
            seed, slot, panels = json.loads(case)
            for style, name, _, _, trials in panels:
                for g, _, giant, _, _, pins in trials:
                    a, b = entry.outcomes(giant)
                    entry.check(pins, [a, b])
                    if a["arrived"] != b["arrived"]:
                        differences.append(
                            {
                                "seed": seed,
                                "seat": slot,
                                "style": style,
                                "name": name,
                                "grid": g,
                                "entryState": pins[0][1],
                                "engine": a["engine"],
                                **{
                                    k + i: v[k]
                                    for i, v in (("Same", a), ("Fast", b))
                                    for k in (
                                        "acquired",
                                        "paid",
                                        "arrived",
                                        "crossed",
                                        "delivered",
                                    )
                                },
                                "rankEligible": False,
                            }
                        )
                    yield giant

    with lzma.open(folder / read.TAPE) as raw:
        rows.append(door(latest(raw), "new"))
    return {"entries": rows, "teleport": differences}


def tables(folder):
    return summarize(*read.read(folder)) | verify_modes(folder)


def stamp(folder):
    modules = [
        Path(__file__),
        *(
            Path(t.__file__)
            for t in (
                old,
                read,
                compared,
                study,
                read.ability_summary,
                read.bow,
                read.melee,
            )
        ),
    ]
    return {
        "rankEligible": False,
        "sensitivity": list(map(str, SHARES)),
        "case": run.stamp(),
        "team": digest(run.cases()),
        "roles": {k: history(k) for k in GROUPS},
        "prior": [
            sha((x.PUBLIC / "evidence.json").read_bytes())
            for x in (ability_review, spear_results)
        ],
        "files": {p.name: sha(p.read_bytes()) for p in modules},
        "tape": sha((folder / read.TAPE).read_bytes()),
    }


def publish(root, out):
    require(
        not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve())
        and (root / "inputs.txt").read_bytes() == encode(run.stamp()),
        "require independent workspace and receipt",
    )
    out.mkdir()
    with lzma.open(out / read.TAPE, "wb", preset=4) as f:
        for j in range(572):
            f.write((root / f"{j}.json").read_bytes() + b"\n")
    validation = [save(out, k, v) for k, v in tables(out).items()]
    (out / "evidence.json").write_bytes(
        encode(stamp(out) | {"tables": validation}) + b"\n"
    )


def verify(folder=PUBLIC):
    meta = json.loads((folder / "evidence.json").read_bytes())
    validation = meta.pop("tables")
    require(encode(meta) == encode(stamp(folder)), "changed input")
    for (k, v), (name, n, h) in zip(tables(folder).items(), validation, strict=True):
        require(
            name == k + ".csv"
            and len(v) == n
            and sha((folder / name).read_bytes()) == h
            and data(folder / name)
            == [{k: str(x) for k, x in row.items()} for row in v],
            "changed result",
        )
    return {v[0]: v[1] for v in validation}


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        publish(*args)
    else:
        print(verify(*args))
