"""Rebuild the 1E, 3A and 3E observations, with no projection to the rankings."""

import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import formation_bend as bend
from . import formation_cases as cases
from . import formation_contact as dark
from . import formation_continue as further
from . import formation_map as maps
from . import formation_march as march
from . import formation_metrics as metrics
from . import formation_secondary as second
from . import formation_trials as base
from .captive_report import data
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .validation import digest, encode

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/formation-20261223"
FILES = ("receipts.csv.gz", "gate.csv", "steading.csv", "ritual.csv")
SITES = tuple(cases.SOURCE)


def pins():
    names = (
        "formation.mjs",
        "formation_bend.mjs",
        "formation_check.mjs",
        "formation_continue.mjs",
        "formation_bend.py",
        "formation_cases.py",
        "formation_contact.py",
        "formation_continue.py",
        "formation_map.py",
        "formation_march.py",
        "formation_metrics.py",
        "formation_report.py",
        "formation_secondary.py",
        "formation_trials.py",
        "clear_exit.mjs",
        "captive_initiative.py",
    )
    return {k: sha((HERE / k).read_bytes()) for k in names}


def versions(root):
    require(not root.resolve().is_relative_to(ROOT.resolve()), "external editions only")
    initial = {site: base.editions(root, site) for site in SITES}
    u = Path(initial["1E"][1])
    old = second.corrected(root, Path(initial["3A"][1]))
    known = maps.marker(root, old)
    paths = {site: [Path(p).name for p in items] for site, items in initial.items()}
    return {
        **paths,
        "hall": bend.amend(u, root, True).name,
        "bend": bend.amend(u, root).name,
        "body": old.name,
        "map": known.name,
        "contact": dark.alter(root, known).name,
        "march": march.revise(root, old).name,
        "posts": march.revise(root, known).name,
    }


def cases_for(get, addr):
    def packet(d, q, code, runner, opt=None):
        key = digest([q, opt] if opt else q)
        row = get(d, key)
        require(
            row["q"] == q
            and row["rankEligible"] is False
            and row["runner"] == digest(runner)
            and row.get("option") == opt
            and (
                code is None
                or (
                    code == row["codes"]
                    if isinstance(code, list)
                    else code == row["program"]
                )
            ),
            "wrong observation " + d,
        )
        return row

    for site in SITES:
        for q in base.inputs(site):
            row = packet("proof/" + site, q, addr[site], base.CODE.read_text())
            yield "opening", row
            if site != "3E":
                for arm in ("single", "post"):
                    later = packet(
                        "later/" + site,
                        q | {"arm": arm},
                        None,
                        further.CODE.read_text(),
                    )
                    further.check(q, arm, later, row)
                    yield "later", later
    for scope in ("hall", "bend", "extra"):
        for q in bend.subjects(scope):
            yield (
                scope,
                packet(
                    "checked-" + scope,
                    q,
                    addr["hall" if scope == "hall" else "bend"],
                    bend.CODE.read_text(),
                ),
            )
    for site in ("3A", "3E"):
        codes = addr[site][:]
        if site == "3A":
            codes[1] = addr["body"]
        for q in second.extra(site):
            yield "extra", packet("secondary/" + site, q, codes, second.driver(site))
    for q in maps.plans():
        prev = packet("mapped", q, addr["map"], maps.driver())
        yield "mapped", prev
        if dark.REASON in prev["summary"]["gaps"]:
            for opt in ("continue", "pause"):
                row = packet("contact", q, addr["contact"], dark.script(), opt)
                require(
                    row["parent"] == prev["program"]
                    and row["prefix"] == prev["prefix"],
                    "contact altered first interception",
                )
                yield opt, row
    for q in march.assignments():
        yield (
            "march",
            packet(
                "march", q, addr["posts" if "map" in q else "march"], march.script()
            ),
        )


def measure(get, addr):
    gate, road, rite = [], [], []
    for phase, doc in cases_for(get, addr):
        q = doc["q"]
        site = q["site"]
        line = {
            "phase": phase,
            "window": q["window"],
            "part": q["part"],
            "seed": q["seed"],
        }
        if "rows" in doc:
            items = doc["rows"]
            require(set(items) == set(q["arms"]), "incomplete branches")
            if "old" in items:
                require(
                    items["old"]["evidence"] == items["copy"]["evidence"],
                    "old replay failed",
                )
            for arm in q["arms"]:
                if arm in ("old", "copy"):
                    continue
                item = items[arm]
                metrics.check_order(q, arm, item["order"])
                if site == "3E":
                    require(
                        arm != "clock" or item["order"] == items["post"]["order"],
                        "retimed initiative",
                    )
                    rite.append(line | {"arm": arm} | metrics.rite(item["evidence"]))
        elif "records" in doc:
            records = doc["records"]
            for arm in ("single", "post", "look", "again"):
                item = records[arm]
                metrics.check_order(q, arm, item["order"])
                if arm in ("look", "again"):
                    require(
                        item["order"] == records["post"]["order"]
                        and (
                            item["decision"]
                            or item["history"] == records["post"]["history"]
                        ),
                        "different input",
                    )
                gate.append(line | {"arm": arm} | metrics.gate(item))
        elif site == "3A":
            metrics.check_order(q, q["arm"], doc["prefix"]["ledger"])
            s = doc["summary"]
            if phase == "march":
                require(
                    all(at >= reported for at, _, _, reported in s["lost"])
                    and all(z["action"] != "paused-clear" for z in s["bumps"]),
                    "branch affected by alternative",
                )
            road.append(
                line
                | {"arm": q["arm"], "assignment": q.get("map", "front")}
                | metrics.road(s)
            )
    return gate, road, rite


def readout(root, addr):
    receipts = []

    def get(folder, key):
        record = json.loads((root / folder / (key + ".json")).read_bytes())
        receipts.append(
            {
                "folder": folder,
                "key": key,
                "record": encode(record).decode(),
                "stamp": digest(record),
            }
        )
        return record

    return (receipts, *measure(get, addr))


def rebuild(receipts, addr):
    iterator = iter(receipts)

    def get(folder, key):
        r = next(iterator)
        x = json.loads(r["record"])
        require(
            (r["folder"], r["key"], r["stamp"]) == (folder, key, digest(x)),
            "altered record",
        )
        return x

    result = measure(get, addr)
    require(next(iterator, None) is None, "extra trial")
    return result


def verify(folder=PUBLIC):
    h = json.loads((folder / "evidence.json").read_bytes())
    require(
        h["schema"] == "local-formation-v1"
        and h["rankEligible"] is h["scoresWritten"] is False
        and h["files"] == pins()
        and [k for k, n, s in h["tables"]] == list(FILES)
        and h["parents"] == {k: v[1] for k, v in cases.SOURCE.items()},
        "obsolete inputs",
    )
    for name, n, stamp in h["tables"]:
        p = folder / name
        require(sha(p.read_bytes()) == stamp and len(data(p)) == n > 0, "wrong " + name)
    for filename, values in zip(
        FILES[1:], rebuild(data(folder / FILES[0]), h["programs"]), strict=True
    ):
        require(
            data(folder / filename)
            == [
                {k: "" if v is None else str(v) for k, v in row.items()}
                for row in values
            ],
            "wrong totals " + filename,
        )
    return h


def emit(root, folder):
    require(not folder.resolve().is_relative_to(ROOT.resolve()), "external output")
    addr = versions(root)
    sources = readout(root, addr)
    folder.mkdir(parents=True)
    h = {
        "schema": "local-formation-v1",
        "rankEligible": False,
        "scoresWritten": False,
        "programs": addr,
        "files": pins(),
        "parents": {k: v[1] for k, v in cases.SOURCE.items()},
        "tables": [
            save(folder, k.split(".")[0], rows, compress=k.endswith(".gz"))
            for k, rows in zip(FILES, sources, strict=True)
        ],
    }
    (folder / "evidence.json").write_text(
        json.dumps(h, indent=2, sort_keys=True) + "\n"
    )
    verify(folder)
    print([(k, n) for k, n, s in h["tables"]])


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    else:
        emit(*map(Path, sys.argv[1:]))
