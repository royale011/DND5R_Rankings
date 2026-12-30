"""Rebuild a conditional 2E comparison. Never writes scores."""

import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import (
    after_urn,
    bargain_report,
    terms,
    truce_exit,
    truce_patience,
    truce_pressure,
    truce_relief,
)
from . import truce_groups as groups
from . import truce_shelf as library
from .captive_report import data
from .chain_catalog import read, require
from .chapter_trials import save
from .continuity_edition import seal
from .live_pilot import sha
from .validation import digest, encode

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/parley-20261223"
CODE = {
    "terms": truce_relief.PARENT,
    "dodge": "6ddf5cf4a68bbddc926df9e728297fc45f639566ea72ca51be725585b04419d5",
    "pressure": "82b7e20e9654d094485ceda56e3b8fd28cc9debb8f5d4200843207067fb712c2",
    "relief": "1eb75d441aab960a873a4885ad363161a6931eda1780ad7749e290ad65c8ae6d",
    "shelf": "4c0a5761a509e29b6afcdfe32d3791e1b0645ccf47bfbdad5bd9c5db88a249e4",
    "obstruction": "e2959081530d2b2302145daf6f9a891a20f2424b3c5806b01dde27293cbdcb20",
}
TABLES = (
    "records.csv.gz",
    "outcomes.csv",
    "paired.csv",
    "offers.csv",
    "books.csv",
    "stops.csv",
)


def reconstruct(root):
    base = terms.build(root)
    actual = {"terms": base.name}
    for k, m in (
        ("relief", truce_relief),
        ("shelf", library),
        ("obstruction", truce_exit),
    ):
        actual[k] = seal(root / "vault", m.files_at(base)).name
    actual["pressure"] = seal(
        root / "vault", truce_pressure.files_at(root / "vault" / actual["relief"])
    ).name
    actual["dodge"] = seal(
        root / "vault", truce_patience.files_at(root / "vault" / actual["pressure"])
    ).name
    require(actual == CODE, "different runtime")


def scripts():
    return {
        k: digest(m.driver())
        for k, m in (
            ("terms", terms),
            ("relief", truce_relief),
            ("shelf", library),
            ("obstruction", terms),
            ("pressure", truce_relief),
            ("dodge", truce_relief),
        )
    }


def pins():
    files = sorted(
        [
            *HERE.glob("truce_*.py"),
            *HERE.glob("truce_*.js.inc"),
            *[
                HERE / k
                for k in (
                    "terms.py",
                    "terms.mjs",
                    "terms_room.js.inc",
                    "terms_policy.js.inc",
                )
            ],
        ]
    )
    src = terms.pins()
    src["#".join(library.DOORS)] = digest(read(*library.DOORS))
    book = "adventure/adventure-tftyp-dit.json"
    for step in (
        "5/entries/4/entries/3",
        "5/entries/4/entries/4/entries/3",
        "5/entries/4/entries/4/entries/4",
        "5/entries/4/entries/4/entries/6",
        "5/entries/9",
        "6",
        "9/entries/5/entries/1",
        "9/entries/5/entries/2",
        "9/entries/6/entries/3",
        "15/entries/5/entries/1",
    ):
        at = "/adventureData/0/data/1/entries/" + step
        src[book + "#" + at] = digest(read(book, at))
    for file, ptr in (
        ("bestiary/bestiary-vgm.json", "/monster/86"),
        ("spells/spells-xphb.json", "/spell/220"),
        ("conditionsdiseases.json", "/status/0"),
    ):
        src[file + "#" + ptr] = digest(read(file, ptr))
    return dict(
        schema="parley-2E-v1",
        scoresWritten=False,
        rankEligible=False,
        files={p.name: sha(p.read_bytes()) for p in files},
        inputs=src,
        parent=sha((after_urn.PUBLIC / "evidence.json").read_bytes()),
        codes=CODE,
        drivers=scripts(),
    )


def study(read_packet):
    drivers = scripts()
    parents = {
        groups.key(v): v
        for v in (
            json.loads(rec["payload"])
            for rec in data(bargain_report.PUBLIC / "receipts.csv.gz")
        )
        if v["q"]["plan"] == "self"
    }

    def get(folder, q):
        v = read_packet(folder, digest(q))
        require(
            v["q"] == q
            and v["driver"] == drivers[folder]
            and v["code"] == CODE[folder],
            "stale or foreign replay",
        )
        return v

    return groups.run(get, parents)


def restore(rows):
    it = iter(rows)

    def load(name, key):
        r = next(it, None)
        require(r and r["folder"] == name and r["key"] == key, "lost or duplicate row")
        payload = json.loads(r["payload"])
        require(r["stamp"] == digest(payload), "altered episode")
        return payload

    tables = study(load)
    require(next(it, None) is None, "extraneous episode")
    return tables


def verify(out=PUBLIC):
    h = json.loads((out / "evidence.json").read_bytes())
    meta = h.pop("tables")
    require(h == pins() and [f for f, n, _ in meta] == list(TABLES), "wrong version")
    after_urn.verify()
    for name, count, stamp in meta:
        require(
            sha((out / name).read_bytes()) == stamp and count > 0, "unexpected " + name
        )
    rows = data(out / TABLES[0])
    require(len(rows) == meta[0][1] == 3585, "wrong population")
    for (filename, n, _), table in zip(meta[1:], restore(rows), strict=True):
        require(
            n == len(table)
            and data(out / filename)
            == [
                {key: "" if val is None else str(val) for key, val in r.items()}
                for r in table
            ],
            "inconsistent " + filename,
        )
    return meta


def publish(root, out):
    require(
        not root.resolve().is_relative_to(ROOT.resolve())
        and not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve()),
        "use fresh external paths",
    )
    reconstruct(root)
    records = []

    def get(folder, key):
        payload = (root / folder / (key + ".json")).read_bytes()
        v = json.loads(payload)
        require(
            encode(v) == payload
            and len(payload) < 120000
            and not any(x in payload for x in (b"/home/", b"/tmp/")),
            "unsafe evidence",
        )
        records.append(
            dict(folder=folder, key=key, payload=payload.decode(), stamp=digest(v))
        )
        return v

    rows = (records, *study(get))
    out.mkdir(parents=True)
    h = pins() | dict(
        tables=[
            save(out, k.split(".")[0], t, compress=k.endswith(".gz"))
            for k, t in zip(TABLES, rows, strict=True)
        ]
    )
    (out / "evidence.json").write_text(json.dumps(h, sort_keys=True, indent=2) + "\n")
    print([(name, n) for name, n, _ in verify(out)])


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    else:
        publish(*map(Path, sys.argv[1:]))
