"""Public evidence only. All raw Sessions and binaries live outside the project."""

import json
import sys
from collections import Counter
from pathlib import Path

from strength.storage import ROOT

from . import fork_controls as controls
from . import fork_patrol as patrol
from . import fork_tables as tables
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha

g = tables.collect
f = g.f
read = g.previous.read
PUBLIC = ROOT / "docs/work-notes/fork-20261222"


def basis():
    paths = [
        g.previous.PUBLIC / "evidence.json",
        f.earlier.report.PUBLIC / "decisions.csv.gz",
        *[
            f.HERE / filename
            for filename in (
                "grid_policy.py",
                "margin_review.py",
                "responder_verify.py",
                "responder_physical.py",
                "responder_shelter.py",
            )
        ],
        *sorted(p for p in f.HERE.glob("fork_*") if p.suffix in (".py", ".inc", ".mjs")),
    ]
    return {p.name: sha(p.read_bytes()) for p in paths}


def export(data, alt, meta, home, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "keep run external")
    area = {
        tuple(point)
        for point in json.loads(
            (
                home
                / "route"
                / "programs"
                / meta["programs"]["route"]["aid-main"]
                / "adventure/ambush-binding.json"
            ).read_text()
        )["floor"]["h8"]
    }
    events, proof = controls.load_trials(home, area)
    meta["geometry"].update(proof["geometry"])
    meta["batches"].update(proof["batches"])
    meta["programs"]["extra"] = proof["programs"]
    alarm, pin = patrol.collect(home, area)
    meta["geometry"].update(pin["geometry"])
    meta["batches"].update(pin["batches"])
    meta["programs"]["watch"] = pin["programs"]
    watch = patrol.results(data, events, alarm)
    meta["primary"] = g.previous.prior.I.j.parent.prior.primary(meta, meta["geometry"])
    main = tables.tables(data, alt)
    intervention, tracking = controls.panels(data, alt, events)
    files = dict(
        days=data,
        breaks=alt,
        stock=events,
        **main,
        intervention=intervention,
        tracking=tracking,
        checks=alarm,
        watch=watch,
    )
    out.mkdir(exist_ok=True, parents=True)
    parts = [
        save(out, name, rows, compress=name in ("days", "breaks", "stock", "matched", "checks"))
        for name, rows in files.items()
    ]
    meta.update(
        scoresWritten=False, rankEligible=False, sources=g.audit.sources(), basis=basis(), files=parts
    )
    (out / "evidence.json").write_text(json.dumps(meta, sort_keys=True, indent=2) + "\n")
    print(meta["primary"], [(k, n) for k, n, h in parts], flush=True)
    public(out)


def public(folder=PUBLIC):
    parent = g.previous.public()
    m = json.loads((folder / "evidence.json").read_text())
    sizes = {
        "days.csv.gz": 3954,
        "breaks.csv.gz": 2498,
        "stock.csv.gz": 1832,
        "summary.csv": 128,
        "paired.csv": 128,
        "transitions.csv": 160,
        "contrasts.csv": 480,
        "history.csv": len(read(g.previous.PUBLIC / "history.csv")) + 1,
        "matched.csv.gz": 4096,
        "intervention.csv": 32,
        "tracking.csv": 56,
        "watch.csv": 8,
        "checks.csv.gz": 800,
    }
    count = Counter()
    for tag, (n, h) in m["batches"].items():
        count[tag.split("-")[0]] += n
    require(
        count
        == dict(
            route=3348,
            care=1364,
            rest=2498,
            lamps=2498,
            night=488,
            spend=838,
            last=506,
            watch=800,
            **{"return": 308},
        )
        and len(m["files"]) == len(sizes)
        and {k: n for k, n, h in m["files"]} == sizes
        and not m["rankEligible"]
        and not m["scoresWritten"]
        and set(m["geometry"])
        == {k for k, (n, h) in m["batches"].items() if n and not k.startswith("lamps-")}
        and all(
            z["primary"] == ("alternating" if z["quarantined"] else "square")
            and "alternating" not in z["quarantined"]
            for z in m["geometry"].values()
        )
        and m["primary"] == g.previous.prior.I.j.parent.prior.primary(parent, m["geometry"])
        and m["basis"] == basis()
        and m["sources"] == g.audit.sources(),
        "changed observations",
    )
    for k, n, stamp in m["files"]:
        require(sha((folder / k).read_bytes()) == stamp and len(read(folder / k)) == n, "changed file " + k)
    return m


def publish(parent, home, out):
    export(*g.collect(parent, home), home, out)


if __name__ == "__main__":
    publish(*(Path(t) for t in sys.argv[1:4]))
