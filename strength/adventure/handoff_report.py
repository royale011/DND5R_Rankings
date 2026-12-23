"""Source-pinned stage results. Does not mutate the ranking or the native parent."""

import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import handoff_catalog as cat
from . import handoff_study as audit
from . import road_report
from .captive_report import data
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .validation import digest, encode

PUBLIC = ROOT / "docs/work-notes/handoff-20261223"
EDITION = "88998d1f25cf87273beb8e733eebe990e1fadc333f22825a6d299cdb0678e88c"
TABLES = (
    "receipts.csv.gz",
    "casks.csv",
    "museum.csv",
    "vault.csv",
    "pairs.csv",
    "stops.csv",
)
SCHEMA = "witnesses-and-custody-v1"


def replay(records, versions):
    it = iter(records)

    def get(name, key):
        row = next(it, None)
        require(
            row and (row["name"], row["key"]) == (name, key), "wrong or missing replay"
        )
        value = json.loads(row["payload"])
        require(digest(value) == row["stamp"], "changed record")
        return value

    tables = audit.study(get, versions)
    require(next(it, None) is None, "unregistered case")
    return tables


def verify(out=PUBLIC):
    h = json.loads((out / "evidence.json").read_bytes())
    require(
        h["schema"] == SCHEMA
        and h["rankEligible"] is h["scoresWritten"] is False
        and h["files"] == cat.files()
        and h["sources"] == cat.sources()
        and h["scripts"] == cat.drivers()
        and digest(h["programs"]) == EDITION
        and h["parent"] == sha((road_report.PUBLIC / "evidence.json").read_bytes())
        and [f[0] for f in h["tables"]] == list(TABLES),
        "different study",
    )
    road_report.verify()
    for file, n, stamp in h["tables"]:
        require(n > 0 and stamp == sha((out / file).read_bytes()), "changed " + file)
    records = data(out / TABLES[0])
    require(len(records) == h["tables"][0][1] == 13243, "missing outcomes")
    for (name, n, _), expected in zip(
        h["tables"][1:], replay(records, h["programs"]), strict=True
    ):
        require(
            len(expected) == n
            and data(out / name)
            == [
                {k: "" if v is None else str(v) for k, v in x.items()} for x in expected
            ],
            "wrong summary " + name,
        )
    return h


def emit(root, out):
    require(
        not root.resolve().is_relative_to(ROOT.resolve())
        and not out.resolve().is_relative_to(ROOT.resolve())
        and not out.exists(),
        "use fresh work folder outside repository",
    )
    versions = cat.programs(root)
    require(digest(versions) == EDITION, "program drift")
    records = []

    def get(name, key):
        blob = (root / name / (key + ".json")).read_bytes()
        value = json.loads(blob)
        require(
            blob == encode(value)
            and len(blob) < 120000
            and b"/home/" not in blob
            and b"/tmp/" not in blob,
            "unsafe publication",
        )
        records.append(
            dict(name=name, key=key, stamp=digest(value), payload=blob.decode())
        )
        return value

    all_rows = (records, *audit.study(get, versions))
    out.mkdir(parents=True)
    header = dict(
        schema=SCHEMA,
        rankEligible=False,
        scoresWritten=False,
        sources=cat.sources(),
        files=cat.files(),
        programs=versions,
        scripts=cat.drivers(),
        parent=sha((road_report.PUBLIC / "evidence.json").read_bytes()),
        tables=[
            save(out, name.split(".")[0], t, compress=name.endswith(".gz"))
            for name, t in zip(TABLES, all_rows, strict=True)
        ],
    )
    (out / "evidence.json").write_text(
        json.dumps(header, indent=2, sort_keys=True) + "\n"
    )
    verify(out)
    print([(f, n) for f, n, _ in header["tables"]])


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    else:
        emit(*map(Path, sys.argv[1:]))
