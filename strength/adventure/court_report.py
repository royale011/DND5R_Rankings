"""Source-pinned court and museum runs. Publish no books, maps, private inputs or ranking rows."""

import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import court_alternate as alternate
from . import court_audit as audit
from . import court_company as company
from . import court_inquiry as inquiry
from . import court_patrol as guard
from . import court_pause as pause
from . import court_results as study
from . import court_token as token
from . import court_watch as watch
from . import exhibit_delay as delay
from . import exhibit_duty as exhibit
from . import truce_report
from .captive_report import data
from .chain_catalog import read, require
from .chapter_trials import save
from .continuity_edition import seal
from .live_pilot import sha
from .validation import digest, encode

PUBLIC = ROOT / "docs/work-notes/court-20261223"
HERE = Path(__file__).parent
VERSION = "library-and-watch-v1"
TABLES = (
    "replays.csv.gz",
    "scenarios.csv",
    "conditions.csv",
    "pairs.csv",
    "patrol.csv",
    "returns.csv",
    "museum.csv",
)
CHILD = "b0eb9c8415711a93f6ad5e8cce133089675d7ec777b5be8634c409cc59d7fdfd"
ROOMS = "cbb6a161f5653ca5ad3411f1600cc7ab27bf9a4fab2eed8d8eb013a55eb1f9bd"
PROGRAMS = {
    "garrison": inquiry.PARENT,
    "inquiry": guard.PARENT,
    "watch": token.PARENT,
    "company": "259ffbaa5a473df10f5ab6978c0ef05a76df537c136f965cf93c8b3b05dfa379",
    "token": "fca88d0af41e4b3cee9703b85a2ddb16d6bb68cd14a246c7cd678237b6eed1f1",
    "pause": CHILD,
    "alternate": "279a67dfa46ccbbe8bb6765e949deddb4a8704514fd773a0967bec3e25cd2089",
    "museum": ROOMS,
    "delay/museum": ROOMS,
}
MODULES = (watch, inquiry, guard, company, token, pause, alternate, exhibit, delay)


def scripts():
    return {
        k: digest(module.driver()) for k, module in zip(PROGRAMS, MODULES, strict=True)
    }


def pins():
    f = sorted(
        {
            p
            for pat in (
                "court_*.py",
                "court_*.js.inc",
                "court_route.mjs",
                "exhibit_duty.py",
                "exhibit_delay.py",
            )
            for p in HERE.glob(pat)
        }
    )
    sources = watch.inputs()
    for file, ptr in (
        token.CUNNING,
        ("class/class-wizard.json", "/classFeature/14"),
        ("variantrules.json", "/variantrule/195"),
        ("actions.json", "/action/6"),
    ):
        sources[file + "#" + ptr] = digest(read(file, ptr))
    return dict(
        version=VERSION,
        rankEligible=False,
        scoresWritten=False,
        previous=sha((truce_report.PUBLIC / "evidence.json").read_bytes()),
        files={p.name: sha(p.read_bytes()) for p in f},
        ward=sources,
        exhibit=exhibit.evidence(),
        programs=PROGRAMS,
        drivers=scripts(),
    )


def reconstruct(root):
    def bind(mod, parent):
        return seal(root / "vault", mod.files_at(parent))

    g = watch.build(root)
    i = bind(inquiry, g)
    w = bind(guard, i)
    museum = exhibit.build(root / "museum-code")
    versions = {
        "garrison": g.name,
        "inquiry": i.name,
        "watch": w.name,
        "token": bind(token, w).name,
        "company": bind(company, w).name,
        "pause": bind(pause, w).name,
        "museum": museum.name,
        "delay/museum": museum.name,
    }
    versions["alternate"] = bind(alternate, root / "vault" / versions["pause"]).name
    require(versions == PROGRAMS, "runtime drift")


def analyse(packet):
    earlier = {
        study.key(v): v
        for v in (
            json.loads(r["payload"])
            for r in data(truce_report.PUBLIC / "records.csv.gz")
            if r["folder"] == "terms"
        )
        if v["q"]["policy"] == "assured"
    }
    drivers = scripts()

    def get(group, s):
        v = packet(group, digest(s))
        hall = group.endswith("museum")
        require(
            v["q"] == s
            and v["rankEligible"] is False
            and v["driver"] == drivers[group]
            and v["edition" if hall else "code"] == PROGRAMS[group],
            "foreign state",
        )
        if hall:
            audit.museum(v)
        else:
            audit.check(v)
        return v

    return study.study(get, earlier)


def restore(records):
    rows = iter(records)

    def packet(group, k):
        row = next(rows, None)
        require(row and row["group"] == group and row["key"] == k, "unmatched opening")
        v = json.loads(row["payload"])
        require(digest(v) == row["stamp"], "changed record")
        return v

    tables = analyse(packet)
    require(next(rows, None) is None, "extra row")
    return tables


def verify(folder=PUBLIC):
    h = json.loads((folder / "evidence.json").read_bytes())
    meta = h.pop("tables")
    require(h == pins() and [e[0] for e in meta] == list(TABLES), "changed contract")
    truce_report.verify()
    for f, count, stamp in meta:
        require(count > 0 and sha((folder / f).read_bytes()) == stamp, "changed " + f)
    rows = data(folder / TABLES[0])
    require(len(rows) == meta[0][1] == 3716, "incomplete sample")
    for (name, n, _), expected in zip(meta[1:], restore(rows), strict=True):
        require(
            len(expected) == n
            and data(folder / name)
            == [
                {k: str(x) if x is not None else "" for k, x in r.items()}
                for r in expected
            ],
            "different " + name,
        )
    return meta


def publish(root, out):
    require(
        not root.resolve().is_relative_to(ROOT.resolve())
        and not out.resolve().is_relative_to(ROOT.resolve())
        and not out.exists(),
        "external only",
    )
    reconstruct(root)
    rows = []

    def get(group, k):
        blob = (root / group / (k + ".json")).read_bytes()
        r = json.loads(blob)
        require(
            encode(r) == blob
            and len(blob) < 110000
            and not any(p in blob for p in (b"/home/", b"/tmp/")),
            "unsafe payload",
        )
        rows.append(dict(group=group, key=k, stamp=digest(r), payload=blob.decode()))
        return r

    tables = (rows, *analyse(get))
    out.mkdir(parents=True)
    manifest = pins() | dict(
        tables=[
            save(out, name.split(".")[0], table, compress=name.endswith(".gz"))
            for name, table in zip(TABLES, tables, strict=True)
        ]
    )
    (out / "evidence.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    )
    print([(f, n) for f, n, s in verify(out)])


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    else:
        publish(*map(Path, sys.argv[1:]))
