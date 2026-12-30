"""Fork at the junction before seeing any subsequent roll. Preserve the endorsed day."""

import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import wagon_report as report
from . import wagon_runs as run
from .chain_catalog import read, require
from .continuity_edition import install, opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle

ed = run.ed
HERE = Path(__file__).parent
SECTIONS = {
    "intel": "6/entries/5/entries/1/items/2",
    "drag": "6/entries/6/entries/1",
    "injury": "7/entries/4/entries/7/entries/3",
    "threat": "7/entries/4/entries/7/entries/4",
    "return": "6/entries/4/entries/8/entries/2",
    "horses": "6/entries/4/entries/4",
}


def sources():
    return {
        k: {
            "ref": f"5etools-src/data/{ed.MOD}#{ed.CH1 + part}",
            "sha256": digest(read(ed.MOD, ed.CH1 + part)),
        }
        for k, part in SECTIONS.items()
    }


def build(dest, base, arm):
    require(
        not dest.resolve().is_relative_to(ROOT.resolve()) and arm in ("probe", "direct", "regroup"),
        "unreviewed route",
    )
    dest.mkdir(exist_ok=True)
    files = opened(base)
    require(sources() == json.loads((HERE / "junction_sources.json").read_text()), "source changed")
    files["adventure/junction.mjs"] = (HERE / "junction.mjs").read_bytes()
    edits = [
        (
            "  function beforeDen(){",
            (HERE / "junction_observe.js.inc").read_text() + "  function beforeDen(){",
        ),
        (
            "{processCaptive,wild,order:plan.order",
            "{processCaptive,wild,recordState:phase=>{trip[phase==='road'?'pre':'rested']=observedAt(phase);},overnight,order:plan.order",
        ),
        ("    p.processCaptive('talk');", "    p.processCaptive('talk');\n    p.recordState('road');"),
    ]
    anchor = "    if(!p.processCaptive('depart'))return stop('no-tool');"
    if arm == "probe":
        files[ed.CASE] = (HERE / "junction_probe.mjs").read_bytes()
        edits.append((anchor, "    p.recordState('rested');return;"))
    if arm == "direct":
        edits.extend(
            [
                (
                    "    if(rest&&p.order==='pursue'){p.restStart();p.wait(p.now()+H);p.restFinish();retrieve();}",
                    "    retrieve();",
                )
            ]
        )
    if arm == "regroup":
        edits.append((anchor, "    p.recordState('rested');p.overnight('junction');\n" + anchor))
    install(files, ed.DAY, edits)
    return seal(dest, files)


def stage(root, out, arm):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external cache")
    out.mkdir(parents=True, exist_ok=True)
    parents = load(root, "links")
    require(parents == report.public()["exit"], "different footprint")
    codes = {k: build(out / "programs", root / "programs" / v, arm).name for k, v in parents.items()}
    if (out / "links.gz").exists():
        require(load(out, "links") == codes, "changed program")
    else:
        record(out, "links", codes)
    return codes


def cases(side, arm, probes=None):
    name = "unled" if arm == "regroup" else "pursue"
    if arm == "probe":
        return run.cases(side, name, None)
    return [run.query(row["q"], name) for row in probes if any(v["route"] == arm for v in row["rules"])]


def execute(root, out, n, arms):
    require(1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external physical")
    for arm in arms:
        codes = stage(root, out / arm, arm)
        for side in run.SIDES:
            folder = out / arm
            obs = None if arm == "probe" else load(out / "probe", side)
            qs = cases(side, arm, obs)
            print(arm, side, len(qs), flush=True)
            if (folder / (side + ".gz")).exists():
                rows = load(folder, side)
            else:
                rows = ed.ed.grid.play(folder, codes, qs, side, n)
                record(folder, side, rows)
            require([x["q"] for x in rows] == qs, "incomplete junction")
            print(arm, side, len(rows), digest(rows), flush=True)
        for p in codes.values():
            verify_bundle(out / arm / "programs" / p, p)


if __name__ == "__main__":
    execute(
        Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), sys.argv[4:] or ("probe", "direct", "regroup")
    )
