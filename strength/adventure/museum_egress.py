"""Reproducible local 1C outcomes and distinct receipts. No overall ranking."""

import argparse
import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import museum_arrival as arrival
from . import museum_attic as attic
from . import museum_checks as checks
from . import museum_credit as credit
from . import museum_flight as flight
from . import museum_lane as lane
from . import museum_lower as lower
from . import museum_outfit as outfit
from . import museum_panel as panel
from . import museum_signal_report as prior
from . import wing_watch
from .captive_report import data
from .chain_catalog import read, require
from .chapter_trials import save
from .live_pilot import sha
from .validation import digest, encode

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/egress-20261224"
CODES = {
    "credit": "3ceaf5fe972527b652128e94cffaf2a99763ee6109439bc020529fd5aee5134d",
    "attic": "eaa489e8f28cee1dea7af9291184a54110f13b7a6466f9af18ca7a24d0541991",
}
DRIVERS = {
    tag: digest(mod.driver()) for tag, mod in [("credit", credit), ("attic", attic)]
}
SCRIPTS = (
    "credit.py",
    "credit.js.inc",
    "attic.py",
    "attic.js.inc",
    "street.js.inc",
    "lane.py",
    "lower.py",
    "flight.py",
    "follow.py",
    "panel.py",
    "checks.py",
    "outfit.py",
    "arrival.py",
    "egress.py",
)
TABLES = (
    "native.csv.gz",
    "window.csv",
    "deliveries.csv",
    "segments.csv.gz",
    "conditions.csv",
    "moves.csv",
    "ascents.csv",
    "lower.csv",
    "conditions-below.csv",
    "kit.csv",
    "ceiling.csv",
    "roles.csv",
    "examples.csv",
)


def contract(cards, spell):
    require(
        cards["Wizard"]["known"] == spell["request"]["expected"]
        and cards["Wizard"]["slots"][0] == 2,
        "wrong wizard",
    )
    outfit.ritual(spell)
    owl = read("bestiary/bestiary-xmm.json", "/monster/332")
    require(
        owl["name"] == "Owl"
        and owl["str"] * 7.5 == 22.5
        and owl["speed"]["fly"] == 60
        and owl["size"] == ["T"]
        and "weighs 10 pounds" in str(read(outfit.CH, outfit.DATA + "/9")),
        "changed burden",
    )
    return dict(
        version="museum-egress-v1",
        rankEligible=False,
        scoresWritten=False,
        editions=CODES,
        drivers=DRIVERS,
        prior=sha((prior.PUBLIC / "evidence.json").read_bytes()),
        rules=outfit.inputs(),
        roles=cards,
        spell=spell,
        repeats=panel.RUNS,
        map=wing_watch.MAP,
        sketch=wing_watch.prior.SKETCH,
        source={s: sha((HERE / ("museum_" + s)).read_bytes()) for s in SCRIPTS},
        dependencies={
            s: sha((ROOT / "strength/adventure" / s).read_bytes())
            for s in (
                "grid_policy.py",
                "doomvault_approach_rules.py",
                "departure/familiar_departure.mjs",
            )
        },
    )


def native(get, cards, cast):
    interim = []
    trips = []
    examples = []
    for prev in credit.former():
        v = get("credit", prev["q"])
        credit.verify(prev, v)
        q = v["q"]
        interim.append(
            dict(
                subject=q["subject"],
                team=q["team"],
                seed=q["seed"],
                key=digest(q),
                control=q.get("omit"),
                entered=v["route"]["why"],
                witness=v["awarded"]["event"],
                handoff=v["awarded"]["handoff"],
                free=None,
                total=None,
            )
        )
    unique = set()
    for q in attic.examples(cards, cast):
        v = get("attic", q)
        trial = arrival.check(q, v, cards, cast)
        trial["key"] = digest(q)
        trips.append(trial)
        # Keep a small set of walk-throughs. Choice of these records has no effect on panel sampling.
        key = (
            q["method"],
            trial["end"],
            q.get("control"),
            trial["rotate"],
            trial["mode"],
        )
        if key not in unique:
            unique.add(key)
            trace = flight.contest(q, q["repeat"], cards, q["method"], q["alternate"])
            panel.inspect(trace, q["expedition"]["bird"], q["alternate"], q["method"])
            require(digest(trace) == q["expedition"]["trace"], "lost chronology")
            for seq, event in enumerate(trace["events"]):
                examples.append(
                    dict(
                        key=trial["key"],
                        method=trial["strategy"],
                        outcome=trial["end"],
                        n=seq,
                        at=event[0],
                        action=event[1],
                        detail=encode(event[2:]).decode(),
                    )
                )
    require(len(interim) == 452 and len(trips) == 714, "new coverage missing")
    return interim, trips, examples


def analyse(get, cards, cast, n):
    old, new, examples = native(get, cards, cast)
    inputs = [(q, cards) for q in attic.approaches()]
    if n > 1:
        import multiprocessing as mp

        with mp.get_context("fork" if sys.platform == "linux" else "spawn").Pool(
            n
        ) as pool:
            parts = pool.map(panel.sample, inputs)
    else:
        parts = list(map(panel.sample, inputs))
    raw = sum(parts, [])
    result, decision = panel.tables(raw)
    require(len(raw) == 12800 and len(result) == 2400, "mismatched openings")
    return (
        old,
        new,
        raw,
        result,
        list(lane.paths()),
        list(lane.alternatives()),
        list(lower.geometry()),
        list(lower.local_tables(cards)),
        list(checks.money(cards)),
        list(checks.ceiling(cards)),
        list(checks.attribution(cards)),
        examples,
    ), decision


def authentic(q, v, tag):
    require(
        v["q"] == q
        and not v["rankEligible"]
        and v["driver"] == DRIVERS[tag]
        and v["edition"] == CODES[tag],
        "foreign run",
    )
    return v


def verify(folder=PUBLIC, workers=1):
    h = json.loads((folder / "evidence.json").read_bytes())
    tables = h.pop("tables")
    ruling = h.pop("ruling")
    require(
        h == contract(h["roles"], h["spell"])
        and [t[0] for t in tables] == list(TABLES),
        "contract drift",
    )
    prior.verify(workers=workers)
    for name, n, stamp in tables:
        require(n and sha((folder / name).read_bytes()) == stamp, "altered " + name)
    raw = data(folder / TABLES[0])
    require(len(raw) == tables[0][1] == 1166, "wrong count")
    records = iter(raw)

    def get(tag, q):
        row = next(records, None)
        require(row and row["group"] == tag and row["key"] == digest(q), "absent run")
        v = json.loads(row["payload"])
        require(row["stamp"] == digest(v), "changed run")
        return authentic(q, v, tag)

    output, gate = analyse(get, h["roles"], h["spell"], workers)
    require(
        next(records, None) is None and gate == ruling and not gate["quarantined"],
        "quarantine or duplicate",
    )
    for (name, n, _), table in zip(tables[1:], output, strict=True):
        require(
            n == len(table)
            and data(folder / name)
            == [
                {k: str(t) if t is not None else "" for k, t in r.items()}
                for r in table
            ],
            "different " + name,
        )
    return tables


def publish(root, out, workers=1):
    require(
        not out.exists()
        and not any(p.resolve().is_relative_to(ROOT.resolve()) for p in (root, out)),
        "fresh external work",
    )
    require(
        CODES == dict(credit=credit.build(root).name, attic=attic.build(root).name),
        "edition drift",
    )
    cast = json.loads((root / "wizard.json").read_bytes())
    require(outfit.summon(root) == cast, "material or ritual drift")
    cards = outfit.profiles(root)
    rows = []

    def get(tag, q):
        blob = (root / tag / (digest(q) + ".json")).read_bytes()
        v = json.loads(blob)
        require(
            encode(v) == blob
            and len(blob) < 65000
            and b"/tmp/" not in blob
            and b"/home/" not in blob,
            "unsafe record",
        )
        rows.append(
            dict(group=tag, key=digest(q), stamp=digest(v), payload=blob.decode())
        )
        return authentic(q, v, tag)

    outcome, decision = analyse(get, cards, cast, workers)
    out.mkdir(parents=True)
    h = contract(cards, cast) | dict(
        ruling=decision,
        tables=[
            save(out, name.split(".")[0], table, compress=name.endswith(".gz"))
            for name, table in zip(TABLES, (rows, *outcome), strict=True)
        ],
    )
    (out / "evidence.json").write_bytes(encode(h) + b"\n")
    return verify(out, workers)


if __name__ == "__main__":
    opt = argparse.ArgumentParser()
    opt.add_argument("--publish", nargs=2, type=Path)
    opt.add_argument("--workers", type=int, choices=range(1, 17), default=1)
    args = opt.parse_args()
    tables = (
        publish(*args.publish, args.workers)
        if args.publish
        else verify(workers=args.workers)
    )
    print([(k, n) for k, n, _ in tables])
