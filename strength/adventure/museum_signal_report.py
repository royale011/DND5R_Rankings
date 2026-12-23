"""Rebuild the response comparisons from the public 1C receipts; no ranking output."""

import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import museum_counts as counts
from . import museum_custody as audit
from . import museum_evidence as evidence
from . import museum_floor as floor
from . import museum_path as path
from . import museum_signal as entrance
from . import museum_sill as sill
from . import roving_report as prev
from .captive_report import data
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .validation import digest, encode

SILL = "a86f4db2ebd85ee3486094248892bece1c8fce779eb6bb3f0e617077528793d7"
PUBLIC = ROOT / "docs/work-notes/signal-20261224"
HERE = Path(__file__).parent
SCRIPTS = (
    "counts",
    "custody",
    "evidence",
    "floor",
    "path",
    "signal",
    "signal_report",
    "sill",
    "threshold",
)
TABLES = (
    "native.csv.gz",
    "sight.csv",
    "posts.csv",
    "old.csv",
    "branches.csv.gz",
    "comparisons.csv",
    "paths.csv",
    "receipts.csv",
)


def contract(cards):
    return dict(
        version="gallery-warnings-1",
        rankEligible=False,
        scoresWritten=False,
        prior=sha((prev.PUBLIC / "evidence.json").read_bytes()),
        map=prev.wing_watch.MAP,
        inputs=evidence.source(),
        code={
            name: sha((HERE / ("museum_" + name + ".py")).read_bytes())
            for name in SCRIPTS
        },
        cards=cards,
        drivers=[digest(entrance.script()), digest(sill.driver())],
        editions=[entrance.PARENT, SILL],
        repeats=counts.N,
    )


def calculate(fetch, cards, workers=1):
    control = audit.prior()
    witnesses = {}
    stages = {}
    summary = []
    entries = []
    for q in entrance.plans():
        v = fetch("foyer", q)
        audit.entrance(v, control[counts.ident(q)], cards)
        if q["visit"] == "witness":
            witnesses[counts.ident(q)] = v
            summary.append(evidence.history(v))
        else:
            entries.append((v, witnesses[counts.ident(q)], cards))
        stages[digest(q)] = v
    receipts = []

    def lookup(q):
        return stages[digest(q)]

    for q in sill.plans(lookup, cards):
        v = fetch("sill", q)
        b = lookup({k: x for k, x in q.items() if k not in ("warrant", "omit")})
        audit.custody(v, b, cards)
        receipts.append(audit.receipt_record(v))
    if workers > 1:
        from multiprocessing import get_context

        with get_context("fork" if sys.platform == "linux" else "spawn").Pool(
            workers
        ) as pool:
            parts = pool.starmap(counts.batch, entries)
    else:
        parts = [counts.batch(*row) for row in entries]
    raw = [v for part in parts for v in part]
    measures, decision = counts.summary(raw)
    require(
        (len(summary), len(entries), len(receipts), len(raw)) == (64, 96, 452, 11264),
        "incomplete comparison",
    )
    return (
        list(evidence.sightlines()),
        list(evidence.layouts()),
        summary,
        raw,
        measures,
        list(path.routes()),
        receipts,
    ), decision


def check(role, q, v):
    label = entrance if role == "foyer" else sill
    require(
        v["q"] == q
        and v["rankEligible"] is False
        and v["edition"] == (entrance.PARENT if role == "foyer" else SILL)
        and v["driver"]
        == digest(label.script() if role == "foyer" else label.driver()),
        "foreign executable",
    )
    return v


def verify(folder=PUBLIC, workers=1):
    h = json.loads((folder / "evidence.json").read_bytes())
    tables = h.pop("tables")
    ruling = h.pop("ruling")
    require(
        h == contract(h["cards"]) and [f for f, n, s in tables] == list(TABLES),
        "contract drift",
    )
    prev.verify()
    for f, n, stamp in tables:
        require(n > 0 and sha((folder / f).read_bytes()) == stamp, "changed " + f)
    receipts = data(folder / TABLES[0])
    require(len(receipts) == tables[0][1] == 612, "native batch")
    rows = iter(receipts)

    def fetch(tag, q):
        r = next(rows, None)
        require(
            r and r["group"] == tag and r["key"] == digest(q), "missing eye witness"
        )
        v = json.loads(r["payload"])
        require(r["stamp"] == digest(v), "altered transfer")
        return check(tag, q, v)

    result, active = calculate(fetch, h["cards"], workers)
    require(
        next(rows, None) is None and active == ruling,
        "extra row or different distance ruling",
    )
    for (name, n, _), table in zip(tables[1:], result, strict=True):
        require(
            len(table) == n
            and data(folder / name)
            == [
                {k: str(t) if t is not None else "" for k, t in r.items()}
                for r in table
            ],
            "changed results " + name,
        )
    return tables


def publish(root, out, workers=1):
    require(
        not out.exists()
        and not any(t.resolve().is_relative_to(ROOT.resolve()) for t in (root, out)),
        "fresh external work directory required",
    )
    require(sill.build(root).name == SILL, "changed registry")
    cards = floor.profiles(root)
    rows = []

    def fetch(tag, q):
        b = (root / tag / (digest(q) + ".json")).read_bytes()
        v = json.loads(b)
        require(
            encode(v) == b
            and len(b) < 60000
            and b"/home/" not in b
            and b"/tmp/" not in b,
            "unsafe record",
        )
        rows.append(dict(group=tag, key=digest(q), stamp=digest(v), payload=b.decode()))
        return check(tag, q, v)

    result, policy = calculate(fetch, cards, workers)
    out.mkdir(parents=True)
    meta = [
        save(out, name.split(".")[0], table, compress=name.endswith(".gz"))
        for name, table in zip(TABLES, (rows, *result), strict=True)
    ]
    (out / "evidence.json").write_bytes(
        encode(contract(cards) | dict(tables=meta, ruling=policy)) + b"\n"
    )
    return verify(out, workers)


if __name__ == "__main__":
    import argparse

    options = argparse.ArgumentParser()
    options.add_argument("--jobs", type=int, choices=range(1, 17), default=1)
    options.add_argument("--publish", nargs=2, type=Path)
    args = options.parse_args()
    meta = (
        publish(*args.publish, args.jobs) if args.publish else verify(workers=args.jobs)
    )
    print([(f, n) for f, n, s in meta])
