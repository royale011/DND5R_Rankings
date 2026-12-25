"""Reconcile every hand and the full opening for the timed field preparation."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from fractions import Fraction as Q
from pathlib import Path

from strength.adventure import flip_report as old
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import choice_cohorts as mix
    from . import wildfire_bond as study
else:
    import choice_cohorts as mix
    import wildfire_bond as study
prior = study.prior
PUBLIC = ROOT / "docs/work-notes/wildfire-20261225"
TAPE = "flames.jsonl.xz"


def wallet(arm, bill):
    c = Counter(dict(zip(study.COLUMNS, bill, strict=True)))
    paid = study.staging(arm)
    require(
        all(type(a) is int and a >= 0 for a in bill)
        and all(c[k] == v for k, v in paid.items())
        and c["remaining"] + c["paid"] == study.MAX
        and c["actions"] == c["paid"]
        and c["summonEnd"] <= int(c["duration"] > 0)
        and c["fire"] == 0
        and c["wakes"] <= c["heals"]
        and c["valid"] <= c["heals"]
        and c["clock"] <= c["duration"]
        and bool(c["valid"]) == bool(c["clock"])
        and c["valid"] <= c["extra"] <= 8 * c["valid"]
        and c["actual"] <= c["extra"],
        "effect outside its duration",
    )
    require(
        c["trigger"] == c["burn"] + c["healing"] <= 5
        and c["trigger"] <= min(c["fallen"], c["entries"])
        and (not c["trigger"] or arm in ("both", "cauterize", "second-use"))
        and c["flameDamage"] <= 12 * c["burn"]
        and c["flameHeal"] <= 25 * c["healing"],
        "reaction out of scope",
    )
    return c


def records(root, choices):
    tags = mix.weights(data(choices / "paths.csv.gz"))
    own = tags[study.DRUID]
    parent = tags["Druid"]
    members = defaultdict(Counter)
    totals = defaultdict(dict)
    control = defaultdict(dict)
    changes = defaultdict(Counter)
    number = 0
    with (
        lzma.open(root / TAPE) as f,
        lzma.open(old.PUBLIC / old.TAPE) as raw,
        lzma.open(prior.PUBLIC / prior.TAPE) as source,
    ):
        stamp = digest(json.loads(next(source))[0])
        for j, (deck, _tasks, seed, crew, _, _) in enumerate(old.prior(None)):
            s, ix, (k, slot, rows) = json.loads(next(f))
            t, previous, _ = json.loads(next(raw))
            require(
                s == stamp
                and t == k == seed
                and slot == prior.probe.draws()[j][1].index(0)
                and deck[ix][0][0] == study.DRUID
                and len(deck[ix][1]) == len(own) == 4,
                "different druid",
            )
            archived = {v[0][2]: v for v in previous if v[0][1] == ix}
            order = [(h, m) for h in range(4) for m in study.ARMS]
            checks = {}
            for (h, arm, costs, shape, record), task in zip(rows, order, strict=True):
                require((h, arm) == task, "missing hand")
                ticket = (j, ix, h, False, "base")
                slim, _ = prior.slim([[list(ticket), seed, slot, shape, record]])
                entry = slim[0]
                outcomes = prior.check_run(entry, ticket, deck, crew)
                if arm in ("plain", "trace", "expired"):
                    require(entry == archived[h], "phantom effect")
                if arm == "second-use":
                    require(entry == checks[h, "both"], "second use changed result")
                checks[h, arm] = entry
                for g, ((x, _), bill) in enumerate(zip(outcomes, costs, strict=True)):
                    number += 1
                    meter = wallet(arm, bill)
                    for band in ("all", "ab"[j // 286]):
                        u = members[prior.GRIDS[g], band, arm, h]
                        u.update(
                            n=1,
                            first=x["first"],
                            dead=x["dead"],
                            unknown=x["unknown"],
                            arrived=x["carried"],
                        )
                        u.update(meter)
                        original = archived[h][2][g][3]
                        d = x["first"] - original
                        changes[prior.GRIDS[g], band, arm, h].update(
                            more=max(0, d), less=max(0, -d)
                        )
        require(not f.read(1) and not raw.read(1), "surplus")
    for row in data(old.earlier.PUBLIC / "hands.csv.gz"):
        if row["identity"] == "Druid":
            control[row["grid"], row["batch"]][int(row["hand"])] = int(row["first"])
    bills = []
    for (grid, band, arm, h), u in sorted(members.items()):
        require(
            u["n"] == (572 if band == "all" else 286)
            and u["first"] + u["dead"] + u["unknown"] == 3 * u["n"],
            "lost encounter",
        )
        totals[grid, band, arm][h] = u["first"]
        bills.append(
            dict(
                grid=grid,
                batch=band,
                arm=arm,
                hand=h,
                **u,
                **changes[grid, band, arm, h],
            )
        )
    rows = []
    for (grid, batch, arm), values in sorted(totals.items()):
        a = mix.mix(parent, control[grid, batch])
        b = mix.mix(own, values)
        q = mix.contrast(a, b)
        for metric in ("more", "less"):
            expected = sum(
                w * changes[grid, batch, arm, h][metric] for h, (_, w) in own.items()
            )
            q[metric] = str(expected)
        raw_total = mix.mix(own, totals[grid, batch, "plain"])[-1]
        require(b[-1] - raw_total == Q(q["more"]) - Q(q["less"]), "unexplained flow")
        rows.append(dict(grid=grid, batch=batch, arm=arm, **q, rankEligible=False))
    clocks = [
        {
            "start": s,
            "speed": t,
            "byMinute": m,
            "byHour": h,
            "leftMinute": max(0, study.HOUR - m),
            "leftHour": max(0, study.HOUR - h),
        }
        for where in ("fork", "near")
        for s, t, m, h in study.travel(where)
    ]
    return {"timing": clocks, "outcomes": rows, "counts": bills}, number


def info(root, choices):
    return {
        "schema": "staged-spirit-v1",
        "rankEligible": False,
        "source": study.sources(),
        "input": [
            sha((p / "evidence.json").read_bytes())
            for p in (old.PUBLIC, prior.PUBLIC, choices)
        ],
        "programs": {
            p.name: sha(p.read_bytes())
            for p in map(Path, (study.__file__, __file__, mix.__file__))
        },
        "signed": sha((root / TAPE).read_bytes()),
    }


def publish(raw, out, cohort):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=3) as file:
        for j in range(572):
            file.write((raw / f"{j}.json").read_bytes() + b"\n")
    tables, n = records(out, cohort)
    report = info(out, cohort)
    report["records"] = n
    report["files"] = [save(out, k, v) for k, v in tables.items()]
    (out / "evidence.json").write_bytes(encode(report) + b"\n")


def verify(root=PUBLIC, cohort=mix.PUBLIC):
    report = json.loads((root / "evidence.json").read_bytes())
    files = report.pop("files")
    n = report.pop("records")
    require(info(root, cohort) == report, "changed binding")
    tables, count = records(root, cohort)
    require(n == count, "missing activation")
    for (k, v), (f, m, pin) in zip(tables.items(), files, strict=True):
        require(
            f.split(".")[0] == k
            and len(v) == m
            and sha((root / f).read_bytes()) == pin
            and data(root / f) == [{a: str(b) for a, b in r.items()} for r in v],
            "inconsistent " + k,
        )
    return n


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 3:
        publish(*args)
    else:
        print(verify(*args))
