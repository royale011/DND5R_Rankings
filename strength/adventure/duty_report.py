"""Rebuild the conditional 1A duty and withdrawal data. Never write a score."""

import json
import sys
from collections import Counter
from pathlib import Path

from strength.storage import ROOT

from . import duty_hearing as hearing
from . import duty_totals as totals
from .chain_catalog import read, require
from .chapter_trials import save
from .live_pilot import sha

L = totals.L
later = hearing.later
PUBLIC = ROOT / "docs/work-notes/duty-20261222"
read_table = L.prev.read


def sources():
    refs = L.proof.pins()
    for name, path, pointer in (
        ("Wolf", "bestiary/bestiary-mm.json", "/monster/425"),
        ("Cunning Action", "class/class-rogue.json", "/classFeature/27"),
        ("sound", *L.v.gate.SOURCES["features"]),
        (
            "robbery",
            "adventure/adventure-pabtso.json",
            "/adventureData/0/data/1/entries/6/entries/4/entries/8/entries/0",
        ),
    ):
        item = read(path, pointer)
        if name in ("Wolf", "Cunning Action"):
            require(item["name"] == name, "new ability")
        refs[name] = [path, pointer, L.digest(item)]
    return refs


def proof():
    paths = [
        L.prev.PUBLIC / "evidence.json",
        L.f.HERE / "grid_policy.py",
        L.f.HERE / "margin_review.py",
        *sorted(p for p in L.f.HERE.glob("duty_*") if p.suffix in (".mjs", ".inc", ".py")),
    ]
    return {p.name: sha(p.read_bytes()) for p in paths}


def build(home, root, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external results")
    z = L.Input(home, root)
    results = {}
    for name, fn in (
        ("moves", L.carry),
        ("gear", L.items),
        ("visits", L.watches),
        ("bank", L.retreats),
        ("reentry", later.visits),
        ("missing", later.missing),
        ("cues", hearing.collect),
    ):
        results[name] = fn(z)
        print(name, len(results[name]), flush=True)
    results.update(totals.tables(results["gear"], results["visits"]))
    results["shore"] = totals.shore(results["bank"])
    results["return"] = later.visit_totals(results["reentry"])
    out.mkdir(exist_ok=True, parents=True)
    files = [
        save(out, k, d, compress=k in ("gear", "bank", "visits", "reentry", "missing", "cues"))
        for k, d in results.items()
    ]
    m = z.meta
    m.update(
        files=files,
        basis=proof(),
        sources=sources(),
        rankEligible=False,
        scoresWritten=False,
        primary=L.shared.previous.prior.I.j.parent.prior.primary(z.previous, m["geometry"]),
    )
    (out / "evidence.json").write_text(json.dumps(m, sort_keys=True, indent=2) + "\n")
    print(m["primary"], [(k, n) for k, n, h in files], flush=True)
    public(out)


def public(out=PUBLIC):
    last = L.prev.public()
    m = json.loads((out / "evidence.json").read_text())
    sizes = {
        "moves.csv": 78,
        "gear.csv.gz": 3596,
        "visits.csv.gz": 4000,
        "bank.csv.gz": 756,
        "reentry.csv.gz": 345,
        "missing.csv.gz": 308,
        "cues.csv.gz": 535,
        "summary.csv": 104,
        "changes.csv": 198,
        "history.csv": len(read_table(L.prev.PUBLIC / "history.csv")) + 1,
        "shore.csv": 42,
        "return.csv": 27,
    }
    counts = Counter()
    for k, (n, signature) in m["batches"].items():
        counts[k.split("/")[0]] += n
    expected = {
        "gear": 3596,
        "times": 911,
        "renewed": 31,
        "pick": 142,
        "care": 78,
        "relay": 78,
        "bankv": 756,
        "second": 291,
        "more": 54,
        "sound": 144,
        "other": 58,
        "sight": 333,
    }
    require(
        counts == expected
        and len(m["files"]) == len(sizes)
        and {k: n for k, n, _ in m["files"]} == sizes
        and m["rankEligible"] is False
        and m["scoresWritten"] is False
        and m["basis"] == proof()
        and m["sources"] == sources()
        and set(m["geometry"]) == {k for k, (n, h) in m["batches"].items() if n}
        and all(
            x["primary"] == ("alternating" if x["quarantined"] else "square")
            and "alternating" not in x["quarantined"]
            for x in m["geometry"].values()
        )
        and m["primary"] == L.shared.previous.prior.I.j.parent.prior.primary(last, m["geometry"]),
        "stale duty proof",
    )
    for file, n, checksum in m["files"]:
        require(
            sha((out / file).read_bytes()) == checksum and len(read_table(out / file)) == n, "changed " + file
        )
    return m


if __name__ == "__main__":
    build(*(Path(t) for t in sys.argv[1:4]))
