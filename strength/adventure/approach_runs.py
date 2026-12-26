"""1A approach, declared window, or actual reunion at the protected junction."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import convoy_edition as ed
from . import convoy_report as report
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle

I = report.info
HERE = Path(__file__).parent
ARMS = ("assemble", "urgent", "alert")
WINDOW = 8 * 3600


def build(folder, parent):
    files = opened(parent)
    files["adventure/approach_clock.mjs"] = (HERE / "approach_clock.mjs").read_bytes()
    day = ed.ed.DAY
    ed.change(
        files,
        day,
        [
            (
                "import {camp,shop",
                "import {atEntrance,perimeter} from './approach_clock.mjs';\nimport {camp,shop",
            ),
            (
                "  function beforeDen(){",
                (HERE / "approach_meet.js.inc").read_text() + "  function beforeDen(){",
            ),
            ("},depart,get ids(){return atWork();}", "},depart,checkMouth,meet,get ids(){return atWork();}"),
            (
                "id!==driver&&ids.includes(id),'party observations only'",
                "(returning||id!==driver)&&ids.includes(id),'party observations only'",
            ),
            (
                "    if(wild&&legs.has(z)",
                """    if(z==='threshold'&&driver&&trip.verdict?.decision==='meet')return [{to:'junction'}];
    if(!trip.meeting&&wild&&legs.has(z)""",
            ),
            (
                "    if(!driver&&plan.order==='pursue')paidRoad('retrieve-oxen');",
                "    if(!driver&&!metShop&&plan.order==='pursue')paidRoad('retrieve-oxen');",
            ),
            (
                "    marchTime+=delta;",
                """    if(trip.meeting&&from==='junction'&&to==='threshold')delta=6000;
    if(trip.meeting&&to==='junction'&&from==='threshold'&&actor(trip.meeting.member).dead){
      marchTime-=4*H;
      trip.meeting.survivorsOnly=true;
    }
    marchTime+=delta;""",
            ),
            ("    const delta=['village','snare','pit']", "    let delta=['village','snare','pit']"),
            (
                """    if(!go('threshold')||!p.processCaptive('threshold')||!(act('light')||act('ignite')))return stop('approach-open');""",
                """    if(!go('threshold')||!p.processCaptive('threshold'))return stop('approach-open');
    if(p.checkMouth()==='meet'){
      if(!go('junction'))return stop('cannot-withdraw');
      p.meet();
      if(!go('threshold'))return stop('unmet');
    }
    if(!(act('light')||act('ignite')))return stop('approach-open');""",
            ),
        ],
    )
    ed.change(
        files,
        ed.ed.CASE,
        [((HERE / "convoy_proof.js.inc").read_text(), (HERE / "approach_proof.js.inc").read_text())],
    )
    return seal(folder, files)


def programs(source, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "logs outside repository")
    codes = load(source, "links")
    require(codes == report.public()["programs"], "unknown driver package")
    root = out / "programs"
    root.mkdir(parents=True, exist_ok=True)
    versions = {k: build(root, source / "programs" / v).name for k, v in codes.items()}
    if (out / "links.gz").exists():
        require(load(out, "links") == versions, "new program required")
    else:
        record(out, "links", versions)
    return versions


def questions(source, side, arm, limit=0):
    require(arm in ARMS and source in I.BLOCKS and side in I.SIDES, "unknown treatment")
    roster = {
        (int(x["level"]), int(x["seed"]), x["grid"]): x["regular"]
        for x in report.read(report.PUBLIC / "decisions.csv.gz")
        if x["source"] == source and x["side"] == side
    }
    require(len(roster) == 1024, "partial roster")
    base = I.j.run.cases(side, "pursue", None) if source == "archive" else I.a.runs.questions(side, "pursue")
    results = []
    for q in base:
        who = roster[q["level"], q["seed"], q["grid"]]
        if who not in I.PEOPLE:
            continue
        r = dict(q, driver=who, window=WINDOW if arm == "urgent" else None)
        if arm == "alert":
            r["freight"] = dict(r["freight"], watch="alarm")
        results.append(r)
    if limit:
        return [q for lv in (1, 2) for q in [x for x in results if x["level"] == lv][:limit]]
    return results


def run(source, out, n, limit, arms):
    require(1 <= n <= 16 and 0 <= limit <= 512, "physical cores")
    versions = programs(source, out)
    for arm in arms or ARMS:
        for tag in ("repeat", "archive"):
            for side in I.SIDES:
                qs = questions(tag, side, arm, limit)
                key = f"{arm}-{tag}-{side}"
                print(key, len(qs), flush=True)
                if not (out / (key + ".gz")).exists():
                    record(out, key, I.j.stage.ed.ed.grid.play(out, versions, qs, side, n))
                rows = load(out, key)
                require([x["q"] for x in rows] == qs, "missing route")
                print(key, len(rows), sum(x["delivered"] for x in rows), digest(rows), flush=True)
    for code in versions.values():
        verify_bundle(out / "programs" / code, code)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5:])
