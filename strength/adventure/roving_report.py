"""Reproduce the conditional trials without scoring unimplemented outcomes."""

import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import (
    court_report,
    reader_aid,
    roving,
    roving_aid,
    roving_front,
    roving_study,
    wing_grip,
    wing_turn,
    wing_watch,
)
from .captive_report import data
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .validation import digest, encode

PUBLIC = ROOT / "docs/work-notes/patrol-20261224"
HERE = Path(__file__).parent
TABLES = (
    "observations.csv.gz",
    "pairs.csv",
    "rolls.csv",
    "returns.csv",
    "separate.csv",
    "overlap.csv",
    "wing.csv",
    "turns.csv",
    "support.csv",
    "grip.csv",
)
CODES = {
    "roving": roving_front.PARENT,
    "response": roving_aid.PARENT,
    "triage": "f3c28c88e421922b4555132df59a79fd9b6bc8c689fa4b85c88aef91da64a30e",
    "wing": wing_watch.FIRST,
    "wingLocal": "8cd12c124e690a36034247dc3df72698b5f97b5727063142fb49f87f56ea5add",
}
DRIVERS = {
    k: digest(
        (
            roving
            if k == "roving"
            else wing_watch
            if k.startswith("wing")
            else roving_front
        ).driver()
    )
    for k in CODES
}
TOTAL = 205 + 339 + 22 + 320 + 512


def pins(cards):
    names = (
        "roving.py",
        "roving.js.inc",
        "roving_front.py",
        "roving_aid.py",
        "roving_audit.py",
        "roving_alert.py",
        "roving_study.py",
        "roving_report.py",
        "wing_watch.py",
        "wing_turn.py",
        "wing_grip.py",
    )
    require(
        set(cards) == {"Fighter", "Ranger", "Rogue"}
        and {c: p["saves"] for c, p in cards.items()}
        == {"Ranger": [2, 5], "Rogue": [-1, 5], "Fighter": [2, 3]}
        and all(
            (v["skill"], v["dex"], v["speed"]) == (5, 3, 30) for v in cards.values()
        ),
        "unexpected profile",
    )
    return dict(
        version="reentry-2e-v13-1",
        rankEligible=False,
        scoresWritten=False,
        files={name: sha((HERE / name).read_bytes()) for name in names},
        base=sha((court_report.PUBLIC / "evidence.json").read_bytes()),
        recovery=sha(reader_aid.PUBLIC.read_bytes()),
        chapter={p: digest(v) for p, v in roving.inputs().items()},
        museum=wing_watch.evidence(),
        rules=wing_turn.rules(),
        grip=wing_grip.inputs(),
        cards=cards,
        codes=CODES,
        drivers=DRIVERS,
    )


def calculate(fetch, cards):
    seen = set()

    def get(tag, q):
        key = digest(q)
        require((tag, key) not in seen, "double counted")
        seen.add((tag, key))
        v = fetch(tag, key)
        require(
            v["q"] == q
            and v["driver"] == DRIVERS[tag]
            and v.get("code", v.get("edition")) == CODES[tag]
            and v["rankEligible"] is False,
            "unverified route",
        )
        return v

    tables = (
        *roving_study.metrics(*roving_study.checked(get)),
        *wing_turn.study(get, cards),
        list(wing_grip.trials(cards)),
    )
    require(
        wing_grip.distance_ruling(
            dict(zip(TABLES[1:], tables, strict=True))["turns.csv"]
        )
        == {"primary": "square", "quarantined": {}},
        "quarantine this published batch and re-evaluate",
    )
    require(len(seen) == TOTAL, "incomplete sample")
    return tables


def verify(folder=PUBLIC):
    report = json.loads((folder / "evidence.json").read_bytes())
    meta = report.pop("tables")
    cards = report["cards"]
    require(
        report == pins(cards) and [r[0] for r in meta] == list(TABLES),
        "contract changed",
    )
    court_report.verify()
    for name, count, stamp in meta:
        require(
            count > 0 and sha((folder / name).read_bytes()) == stamp, "altered " + name
        )
    rows = data(folder / TABLES[0])
    require(len(rows) == TOTAL == meta[0][1], "extra or missing trial")
    queue = iter(rows)

    def fetch(tag, key):
        x = next(queue, None)
        require(x and x["run"] == tag and x["key"] == key, "missing assignment")
        v = json.loads(x["record"])
        require(digest(v) == x["stamp"], "modified receipt")
        return v

    for (name, count, _), expected in zip(
        meta[1:], calculate(fetch, cards), strict=True
    ):
        require(
            count == len(expected)
            and data(folder / name)
            == [
                {k: str(a) if a is not None else "" for k, a in r.items()}
                for r in expected
            ],
            "different " + name,
        )
    return meta


def publish(root, out):
    require(
        all(not f.resolve().is_relative_to(ROOT.resolve()) for f in (root, out))
        and not out.exists(),
        "fresh external path",
    )
    codes = {
        k: mod(root).name
        for k, mod in zip(
            CODES,
            (
                roving.build,
                roving_front.build,
                roving_aid.build,
                wing_watch.build,
                wing_watch.second,
            ),
            strict=True,
        )
    }
    require(codes == CODES, "changed simulation")
    cards = wing_turn.profiles(root)
    rows = []

    def fetch(tag, key):
        raw = (root / tag / (key + ".json")).read_bytes()
        v = json.loads(raw)
        require(
            raw == encode(v)
            and len(raw) < 110000
            and not any(p in raw for p in [b"/home/", b"/tmp/"]),
            "unsafe or noncanonical record",
        )
        rows.append(dict(run=tag, key=key, stamp=digest(v), record=raw.decode()))
        return v

    tables = (rows, *calculate(fetch, cards))
    out.mkdir(parents=True)
    meta = [
        save(out, name.split(".")[0], table, compress=name.endswith(".gz"))
        for name, table in zip(TABLES, tables, strict=True)
    ]
    (out / "evidence.json").write_bytes(encode(pins(cards) | dict(tables=meta)) + b"\n")
    return verify(out)


if __name__ == "__main__":
    result = verify() if len(sys.argv) == 1 else publish(*map(Path, sys.argv[1:]))
    print([(k, n) for k, n, _ in result])
