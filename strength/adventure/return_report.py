"""Publish the auditable 1A receipts separately from any ratings."""

import json
import sys
from collections import Counter
from pathlib import Path

from strength.storage import ROOT

from . import captive_report, return_boundary, return_flood
from . import return_records as audit
from . import return_spells as spells
from . import return_summary as tables
from .chain_catalog import read, require
from .chapter_trials import save
from .live_pilot import sha
from .margin_review import LABELS, classify
from .validation import digest

PUBLIC = ROOT / "docs/work-notes/returns-20261222"
HERE = Path(__file__).parent
COMPRESSED = {"boundary_plays", "records", "paired", "spells", "strategy_pairs"}
NAMES = {
    "flood",
    "boundary_plays",
    "boundary",
    "records",
    "summary",
    "roads",
    "paired",
    "pending",
    "changes",
    "history",
    "spells",
    "strategy",
    "strategy_pairs",
    "exposure",
}
METRICS = (
    "openCargo",
    "openHostage",
    "cargo",
    "hostage",
    "westClear",
    "selfSafe",
    "othersSafe",
    "selfDead",
    "othersDead",
    "unknown",
)
FORMER = audit.earlier


def csv(folder, key):
    require(key in NAMES, "unknown results")
    return folder / (key + (".csv.gz" if key in COMPRESSED else ".csv"))


def load_table(key, folder=PUBLIC):
    return FORMER.read_table(csv(folder, key))


def sources():
    module = "adventure/adventure-pabtso.json"
    base = "/adventureData/0/data/1/entries/"
    pins = FORMER.refs()
    for label, ptr in {
        "wagon": "6/entries/3/entries/0",
        "stock": "6/entries/3/entries/1",
        "loss": "6/entries/4/entries/8/entries/0",
        "stores": "7/entries/4/entries/9/entries/6",
        "otherOwner": "7/entries/4/entries/9/entries/8/entries/0",
        "map": "7/entries/4/entries/1/images/0",
    }.items():
        pins[label] = [module, base + ptr, digest(read(module, base + ptr))]
    for label, path, ptr in (
        ("damage", "book/book-xphb.json", "/bookData/0/data/1/entries/17/entries/4"),
        (
            "receipt",
            module,
            "/adventureData/0/data/2/entries/6/entries/4/entries/2/entries/0",
        ),
    ):
        pins[label] = [path, ptr, digest(read(path, ptr))]
    return pins


def dependencies():
    files = [
        HERE / ("return_" + s + ".py")
        for s in (
            "openings",
            "controls",
            "ridge",
            "checkpoint",
            "loss",
            "follow",
            "verify",
            "records",
            "summary",
            "reserve",
            "edges",
            "flood",
            "boundary",
            "spells",
            "report",
        )
    ]
    files.extend(HERE / ("return_" + s + ".js.inc") for s in ("cover", "fall", "help"))
    files.extend(
        HERE / (s + ".py")
        for s in (
            "convoy_inputs",
            "priority_runs",
            "fork_courier",
            "duty_exit",
            "duty_return",
            "duty_check",
            "duty_later",
            "custody_verify",
            "branch_formation",
        )
    )
    files.extend(
        (
            HERE / "return_map.mjs",
            FORMER.PUBLIC / "evidence.json",
            HERE / "duty_exit.js.inc",
            HERE / "duty_return.js.inc",
        )
    )
    return {str(f.relative_to(ROOT)): sha(f.read_bytes()) for f in files}


def exposure(pending):
    result = []
    for src in audit.SCOPE:
        for l in audit.start.LEVELS:
            for grid in audit.start.MODES:
                for side in audit.start.SIDES:
                    items = [
                        r
                        for r in pending
                        if (r["source"], r["level"], r["grid"], r["side"])
                        == (src, l, grid, side)
                    ]
                    for k in sorted({r["kind"] for r in items}):
                        rows = [r for r in items if r["kind"] == k]
                        result.append(
                            {
                                "source": src,
                                "level": l,
                                "grid": grid,
                                "side": side,
                                "kind": k,
                                **{
                                    name: sum(q[name] for q in rows)
                                    for name in (
                                        "mass",
                                        *METRICS,
                                        "delayed",
                                        "aloneCount",
                                        "wide",
                                        "flagged",
                                    )
                                },
                            }
                        )
    return result


def reduce(rows, leaves, impacts):
    results = tables.report(rows)
    results["exposure"] = exposure(results["pending"])
    cells = tables.roots(rows)
    result = spells.results(leaves, cells)
    results.update(result)
    labels = Counter()
    for row in result["strategy"]:
        if row["panel"] != "all":
            d = row["delta"]
            labels[classify((d, d), (0, 0))] += 1
    results["history"].append(
        {
            "scope": "follow-early-spell",
            "n": sum(labels.values()),
            **{k: labels[k] for k in LABELS},
        }
    )
    results["boundary"] = return_boundary.reduce(cells, impacts, results["history"])
    return {"boundary_plays": impacts, "records": rows, "spells": leaves, **results}


def build(home, prior, history, work, out, west, guard):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external results only")
    data, meta = audit.gather(home, prior, history, work, west, guard, True)
    leaves = spells.read(home, work, guard, meta)
    leaves += spells.read(home, work, guard, meta, True)
    impacts = return_boundary.collect(work, west, guard, meta)
    flood = return_flood.rerun(work, west, guard, 1, meta, (data, leaves, impacts))
    results = reduce(data, leaves, impacts)
    results["flood"] = flood
    out.mkdir(exist_ok=True, parents=True)
    meta.update(
        sources=sources(),
        dependencies=dependencies(),
        rankEligible=False,
        scoresWritten=False,
        version=tables.old.scoring.VERSION,
        primary=captive_report.primary(FORMER.public(), meta["geometry"]),
        files=[
            save(out, k, v, compress=k in COMPRESSED)
            for k, v in sorted(results.items())
        ],
    )
    (out / "evidence.json").write_text(
        json.dumps(meta, indent=2, sort_keys=True) + "\n"
    )
    public(out)
    print({k: len(v) for k, v in results.items()}, meta["primary"], flush=True)


def public(folder=PUBLIC):
    header = json.loads((folder / "evidence.json").read_bytes())
    before = FORMER.public()
    require(
        header["rankEligible"] is False
        and header["scoresWritten"] is False
        and header["version"] == tables.old.scoring.VERSION
        and header["sources"] == sources()
        and header["dependencies"] == dependencies()
        and digest(header["protocol"]["protocol"]) == digest(audit.start.PROTOCOL)
        and header["protocol"]["inputs"]
        == {s: digest(audit.start.questions(s)) for s in audit.start.SIDES}
        and header["codes"]["original"]
        == FORMER.report.public()["baseline"]["programs"]
        and header["protocol"]["programs"]
        == audit.start.road.gate.public()["programs"]["probe"],
        "wrong enrollment",
    )
    require(
        set(header["blocks"]) == set(header["geometry"])
        and all(
            t["primary"] == ("alternating" if t["quarantined"] else "square")
            and "alternating" not in t["quarantined"]
            for t in header["geometry"].values()
        )
        and header["primary"] == captive_report.primary(before, header["geometry"]),
        "invalid fallback",
    )
    counts = Counter()
    for label, (n, d, h, q) in header["blocks"].items():
        require(n > 0 and all(len(v) == 64 for v in (d, h, q)), "missing proof")
        counts[label.split("/")[0]] += n
    expected = {csv(folder, k).name: k for k in NAMES}
    require(
        len(header["files"]) == len(expected)
        and {f for f, _, _ in header["files"]} == set(expected),
        "lost output",
    )
    for name, n, h in header["files"]:
        k = expected[name]
        table = load_table(k, folder)
        require(
            sha((folder / name).read_bytes()) == h and n == len(table) > 0, "stale " + k
        )
        if k == "records":
            require(
                n
                == sum(counts.values())
                - counts["reserve"]
                - counts["adaptive"]
                - counts["boundary"]
                - counts["flood"]
                + FORMER.report.SIZES["baseline"]
                and Counter(x["source"] for x in table if x["method"] == "origin")
                == {"old": 4789, "fresh": 4741},
                "missing opening",
            )
        later = sum(
            t[0]
            for name, t in header["blocks"].items()
            if name.startswith("flood/edge-")
        )
        if k == "flood":
            require(n == counts["flood"] - later, "missed flood")
        if k == "boundary_plays":
            require(n == counts["boundary"] + later, "missing exposure")
        if k == "spells":
            require(
                n
                == sum(
                    counts[t] - header["blocks"][t + "/loss"][0]
                    for t in ("adaptive", "reserve")
                ),
                "unverified defeat",
            )
        if k in ("paired", "strategy_pairs", "summary", "strategy"):
            require(
                n
                == {
                    "paired": 4096,
                    "strategy_pairs": 2048,
                    "summary": 140,
                    "strategy": 12,
                }[k],
                "missing conditions",
            )
    return header


if __name__ == "__main__":
    build(*(Path(v) for v in sys.argv[1:6]), *sys.argv[6:8])
