"""One paid adjacent step when a newly observed obstruction strands a mover in transit."""

import base64
import gzip
import json
import sys
import tempfile
from pathlib import Path

from strength.storage import ROOT

from . import grid_policy
from . import lane_compare as cross
from . import lane_mounts as rider
from .chain_catalog import require
from .chapter_trials import save
from .continuity_edition import install, opened, seal
from .live_pilot import sha
from .ritual_trials import load, record
from .validation import digest, verify_bundle

HERE = Path(__file__).parent
MARK = "Movement continuation inside occupied space"
ARMS = ("preserve", "choice")


def child(work, parent):
    work.mkdir(exist_ok=True)
    files = opened(parent)
    terms = "adventure/giants_turns.mjs"
    # Only the existing stop event gets a continuation. No second search.
    text = files[terms].decode()
    old = next(v for v in text.splitlines() if MARK in v)
    require(old.strip().startswith("if(inside)"), "stop condition changed")
    install(
        files,
        terms,
        [
            ("function stop(reason){", "function stop(reason,attempted=null){"),
            (
                "stop('destination cannot be entered or used as an endpoint');",
                "stop('destination cannot be entered or used as an endpoint',q.p);",
            ),
            (
                "stop('reaction changed destination or movement price');",
                "stop('reaction changed destination or movement price',q.p);",
            ),
            (old, (HERE / "lane_obstacle.js.inc").read_text()),
        ],
    )
    return seal(work, files)


def rows(root, mode, arm):
    data = load(root, "2A-" + mode + "-" + arm)
    parent = root / "fields" / data["program"]
    verify_bundle(parent, parent.name)
    return parent, data["rows"]


def issue(x):
    return any(e["kind"] == "ending" and any(MARK in t for t in e["material"]) for e in x["events"])


def subset(root, arm):
    selected = set()
    for mode in grid_policy.MODES:
        _, src = rows(root, mode, arm)
        selected.update(x["q"]["seed"] for x in src if issue(x))
    return selected


def run(root, out, n):
    require(
        1 <= n <= 16 and all(not p.resolve().is_relative_to(ROOT.resolve()) for p in (root, out)),
        "external location",
    )
    out.mkdir()
    for arm in ARMS:
        ids = subset(root, arm)
        for mode in grid_policy.MODES:
            parent, src = rows(root, mode, arm)
            program = child(out / "fields", parent)
            home = program / "adventure"
            qs = [v["q"] for v in src if v["q"]["seed"] in ids]
            require(len(qs) == len(ids) > 0, "different or empty comparison")
            data = rider.base.jobs(
                [*rider.base.NODE, str(home / "lane_field.mjs"), "2A", arm, str(home)], qs, n, 1
            )
            results = [json.loads(gzip.decompress(base64.b64decode(v, validate=True))) for v in data]
            record(out, mode + "-" + arm, {"program": program.name, "rows": results})
            print(mode, arm, len(data), digest(results), flush=True)


def detail(mode, arm, before, after):
    require(before["q"] == after["q"], "other conditions")
    a, b = (cross.street("2A", mode, arm, x) for x in (before, after))
    events = after["events"]
    reroutes = [(j, e) for j, e in enumerate(events) if e["kind"] == "reroute"]
    require(bool(reroutes) == issue(before) and (reroutes or before == after), "unrelated change")
    for pos, e in reroutes:
        path = next(t for t in events[pos + 1 :] if t["kind"] == "path" and t["id"] == e["id"])
        if e["to"] is not None:
            delta = [abs(x - y) for x, y in zip(e["from"], e["to"], strict=True)]
            fee = 5 + 5 * int(mode == "alternating" and e["phase"] and min(delta) > 0)
            grid_policy.consistent(
                max(delta) == 5 and min(delta) in (0, 5) and fee == e["cost"] <= e["remaining"],
                "new step price",
            )
        if e["committed"]:
            require(
                path["path"][-1] == e["to"]
                and path["steps"][-1] == e["cost"]
                and path["budget"] - path["spent"] == e["remaining"] - e["cost"],
                "unpaid reroute",
            )
        else:
            require(path["budget"] - path["spent"] == e["remaining"], "failed step charged")
    return {
        "grid": mode,
        "arm": arm,
        "seed": a["seed"],
        "stops": len(reroutes),
        "walked": sum(e["committed"] for _, e in reroutes),
        "owners": "/".join(e["id"] for _, e in reroutes),
        "fees": sum(e["cost"] for _, e in reroutes if e["committed"]),
        "attacks": b["strike"] - a["strike"],
        "prior": a["objectives"],
        "after": b["objectives"],
        "fromRound": a["round"],
        "toRound": b["round"],
        "stop": b["why"],
        "parent": a["receipt"],
        "receipt": b["receipt"],
    }


def basis():
    return {
        f: sha((HERE / f).read_bytes())
        for f in ("lane_obstacle.py", "lane_obstacle.js.inc", "lane_mounts.py", "lane_compare.py")
    }


def build(root, work, out):
    require(all(not p.resolve().is_relative_to(ROOT.resolve()) for p in (root, work, out)), "external folder")
    data = []
    groups = {m: {} for m in grid_policy.MODES}
    witness = {}
    with tempfile.TemporaryDirectory(dir=work) as d:
        for arm in ARMS:
            ids = subset(root, arm)
            for mode in grid_policy.MODES:
                parent, src = rows(root, mode, arm)
                key = mode + "-" + arm
                z = load(work, key)
                require(child(Path(d), parent).name == z["program"], "changed executable")
                verify_bundle(work / "fields" / z["program"], z["program"])
                witness[key] = digest(z)
                for x, y in zip((t for t in src if t["q"]["seed"] in ids), z["rows"], strict=True):
                    data.append(detail(mode, arm, x, y))
                    groups[mode][arm, x["q"]["seed"]] = y
    out.mkdir()
    meta = {
        "basis": basis(),
        "hashes": witness,
        "geometry": grid_policy.choose(groups, cross.route),
        "rankEligible": False,
        "files": [save(out, "obstruction", data)],
    }
    (out / "obstruction.json").write_text(json.dumps(meta, sort_keys=True, indent=2) + "\n")


def public(folder=cross.FOLDER):
    info = json.loads((folder / "obstruction.json").read_bytes())
    require(
        info["basis"] == basis()
        and not info["rankEligible"]
        and set(info["hashes"]) == {m + "-" + arm for m in grid_policy.MODES for arm in ARMS},
        "wrong rerun",
    )
    [(filename, n, expected)] = info["files"]
    require(
        filename == "obstruction.csv" and sha((folder / filename).read_bytes()) == expected,
        "obstruction records",
    )
    data = cross.lane.initial.old.read(folder / filename)
    parents = cross.lane.initial.old.read(folder / "mounted.csv.gz")
    selected = {(x["plan"], x["seed"]) for x in parents if MARK in x["why"]}
    proof = {
        (x["grid"], x["plan"], x["seed"]): x["receipt"] for x in parents if (x["plan"], x["seed"]) in selected
    }
    require(
        len(data) == len(proof) == n
        and proof == {(x["grid"], x["arm"], x["seed"]): x["parent"] for x in data},
        "different rider opening",
    )
    return info


if __name__ == "__main__":
    a, b = map(Path, sys.argv[1:3])
    if sys.argv[3] == "report":
        build(a, b, Path(sys.argv[4]))
    else:
        run(a, b, int(sys.argv[3]))
