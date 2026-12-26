"""Rebuild checkable evidence for the same 128 starts. No scores or roster publication."""

import json
import lzma
import sys
from collections import Counter
from pathlib import Path

from . import (
    grid_policy,
    rejoin,
    rejoin_boost,
    rejoin_check,
    rejoin_coach,
    rejoin_field,
    rejoin_first,
    rejoin_gala,
    rejoin_pause,
    rejoin_repeat,
    rejoin_reserve,
    rejoin_ritual,
    soul_report,
    soul_scope,
)
from . import rejoin_stats as stats
from .captive_report import data
from .chain_catalog import read, require
from .chapter_trials import save
from .live_pilot import ROOT, sha
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/rejoin-20261224"
TAPE = "sessions.jsonl.xz"
PROGRAMS = {
    "joining": (rejoin, rejoin_boost.PARENT),
    "breathing": (
        rejoin_pause,
        "4e3840edf61f34eadc69cc7e10909f77a93586a41683f83ffd4c5a6ac855478f",
    ),
    "coach": (
        rejoin_coach,
        "0e3dd31fa7a01e4f83d0a70b3277b3e589c6d0904b6840cdb8937e118626456a",
    ),
    "cooperate": (
        rejoin_first,
        "0e3dd31fa7a01e4f83d0a70b3277b3e589c6d0904b6840cdb8937e118626456a",
    ),
    "again": (
        rejoin_repeat,
        "0e3dd31fa7a01e4f83d0a70b3277b3e589c6d0904b6840cdb8937e118626456a",
    ),
    "boost": (
        rejoin_boost,
        "a8fdb4777bca3b83fe212d00a7da9593af7449b58a75eede82f7f85b5f6f1edd",
    ),
    "reserve": (
        rejoin_reserve,
        "4ce42b8efdaa3b05401f895952c308f1aa38b4a2624583a09795a3adabee0314",
    ),
    "field": (
        rejoin_field,
        "afdde849fdd0345799c617f341b7c83f6f18acc4d50e69b8191d50fa4e11c69c",
    ),
}
FILES = (
    "rejoin.py",
    "rejoin_reserve.py",
    "rejoin_gala.py",
    "rejoin_field.py",
    "rejoin_repeat.py",
    "rejoin_coach.py",
    "rejoin_first.py",
    "rejoin_world.js.inc",
    "rejoin_care.js.inc",
    "rejoin_door.js.inc",
    "rejoin_lab.js.inc",
    "rejoin_check.py",
    "rejoin_ritual.py",
    "rejoin_pause.py",
    "rejoin_boost.js.inc",
    "rejoin_boost.py",
    "rejoin_stats.py",
    "rejoin_report.py",
)


def references():
    prior = rejoin.prior.PUBLIC
    old = json.loads((prior / "evidence.json").read_bytes())
    require(
        sha((prior / rejoin.prior.TAPE).read_bytes()) == old["tape"], "changed control"
    )
    inputs = [
        ("spells/spells-xphb.json", "/spell/1"),
        ("book/book-xphb.json", "/bookData/0/data/1/entries/17/entries/9"),
    ]
    inputs.extend(
        (rejoin.roving.BOOK, rejoin.roving.ZONE + item)
        for item in (
            "/5/entries/4/entries/4",
            "/5/entries/6",
            "/5/entries/7",
            "/9/entries/5",
            "/9/entries/6",
        )
    )
    return {
        "schema": "rejoin-v1",
        "rankEligible": False,
        "scoresWritten": False,
        "program": {tag: [h, digest(m.driver())] for tag, (m, h) in PROGRAMS.items()},
        "controls": [
            sha((d / "evidence.json").read_bytes()) for d in [prior, soul_report.PUBLIC]
        ],
        "sources": {f + "#" + k: digest(read(f, k)) for f, k in inputs},
        "local": {f: sha((HERE / f).read_bytes()) for f in FILES},
    }


def calculate(load):
    meta = references()
    records = rejoin.frozen()
    paired = {r: {} for r in grid_policy.MODES}
    parties = {"before": records, "continue": {}, "first": {}} | {
        f"rank{n}-{who}": {} for n, who in rejoin_boost.ROUTES
    }
    boosts = {}
    lower = []
    responses = []
    steps = []
    seen = set()
    counts = Counter()
    for tag, (m, _) in PROGRAMS.items():
        if tag == "again":
            parties["again"] = parties["first"].copy()
        basis = (
            parties["first"]
            if tag == "again"
            else boosts
            if tag == "field"
            else records
        )
        for q in m.cases(basis):
            key = digest(q)
            require((tag, key) not in seen, "reused run")
            v = load(tag, key, q)
            require(
                v["q"] == q and [v["code"], v["driver"]] == meta["program"][tag],
                "stale run",
            )
            k = stats.point(v)
            parent = records[k]
            name = stats.variant(tag, v, parent)
            rejoin_check.verify(v, parent)
            if tag == "reserve":
                lower.append(v)
            if tag == "boost":
                boosts[rejoin_field.key(q)] = v
            if tag == "field":
                anchor = boosts[rejoin_field.key(q)]
                rejoin_check.field(anchor, v)
                if not q["coach"]:
                    responses.append((stats.variant("boost", anchor, parent), k, v))
            slot = (tag, name, *k[:2])
            require(slot not in paired[k[2]], "duplicate opening")
            paired[k[2]][slot] = v
            if name in parties:
                if tag == "again":
                    plain = parties["first"][k]
                    require(
                        plain["start"]["actors"] == v["start"]["actors"]
                        and plain["rolls"][0] == v["rolls"][0],
                        "different first check",
                    )
                    if not rejoin_repeat.offered(plain):
                        require(
                            stats.record(plain) == stats.record(v),
                            "changed without retry",
                        )
                else:
                    require(k not in parties[name], "duplicate condition")
                parties[name][k] = v
            if tag == "field" or v["branch"] or v.get("rests") or v["stop"] == "alert":
                steps.append(stats.incidents(v, tag, name, key))
            counts[tag] += 1
            seen.add((tag, key))
    require(
        counts["again"] > 0
        and counts["field"]
        and counts
        == {
            "reserve": 360,
            "field": counts["field"],
            "again": counts["again"],
            "joining": 278,
            "breathing": 36,
            "coach": 24,
            "cooperate": 256,
            "boost": 1024,
        },
        "missing trial",
    )
    meta["counts"] = dict(counts)
    meta["distance"] = grid_policy.choose(
        paired, lambda mode, _k, v: soul_scope.inspect(v, mode)
    )
    require(meta["distance"]["primary"] == "square", "review whole-batch fallback")
    appointments = rejoin_ritual.rows()
    for rank, omit in rejoin_boost.ROUTES:
        name = f"rank{rank}-{omit}"
        parties[name + "-raw"] = parties[name].copy()
    for name, k, v in responses:
        parties[name][k] = v
    ledger, results = stats.summarize(parties)
    healing, pressure = stats.spend(lower, parties)
    ref, workers = rejoin_gala.collect()
    meta["staff"] = json.loads(encode(ref))
    return meta, {
        "reserve": healing,
        "pressure": pressure,
        "staff": workers,
        "table": appointments,
        "table-net": stats.rituals(appointments),
        "openings": ledger,
        "summary": results,
        "decisions": steps,
    }


def publish(root, destination):
    require(
        not destination.exists()
        and not root.resolve().is_relative_to(ROOT.resolve())
        and not destination.resolve().is_relative_to(ROOT.resolve()),
        "use a fresh external folder",
    )
    rejoin_gala.cold(root / "street")
    for _, address in PROGRAMS.values():
        verify_bundle(root / "vault" / address, address)
    destination.mkdir(parents=True)
    with lzma.open(destination / TAPE, "wb", preset=3) as stream:

        def load(tag, key, q):
            v = json.loads((root / tag / (key + ".json")).read_bytes())
            require(v["q"] == q, "changed request")
            record = encode([tag, key, {k: x for k, x in v.items() if k != "q"}])
            require(
                len(record) < 524288
                and b"/home/" not in record
                and b"/tmp/" not in record,
                "not for publication",
            )
            stream.write(record + b"\n")
            return v

        meta, tables = calculate(load)
    meta["tape"] = sha((destination / TAPE).read_bytes())
    meta["tables"] = [
        save(destination, k, rows, compress=k == "openings")
        for k, rows in tables.items()
    ]
    (destination / "evidence.json").write_bytes(encode(meta) + b"\n")
    return meta["counts"]


def verify(folder=PUBLIC):
    meta = json.loads((folder / "evidence.json").read_bytes())
    files = meta.pop("tables")
    require(meta.pop("tape") == sha((folder / TAPE).read_bytes()), "changed log")
    with lzma.open(folder / TAPE) as stream:

        def load(tag, key, q):
            label, identity, v = json.loads(next(stream))
            require((label, identity) == (tag, key) and "q" not in v, "reordered run")
            return v | {"q": q}

        expected, tables = calculate(load)
        require(expected == meta and next(stream, None) is None, "stale evidence")
    for (k, rows), (name, n, h) in zip(tables.items(), files, strict=True):
        require(
            name == k + ".csv" + (".gz" if k == "openings" else "")
            and len(rows) == n
            and sha((folder / name).read_bytes()) == h
            and data(folder / name)
            == [
                {k: str(v) if v is not None else "" for k, v in r.items()} for r in rows
            ],
            "changed " + k,
        )
    return meta["counts"]


if __name__ == "__main__":
    paths = list(map(Path, sys.argv[1:]))
    require(len(paths) <= 2, "expected [folder] or [runs new-folder]")
    print(publish(*paths) if len(paths) == 2 else verify(*paths))
