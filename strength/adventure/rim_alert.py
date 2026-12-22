"""A warning spoken before emerging. Offer it only for a verified, uninterrupted sighting."""

import gzip
import json
import sys
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import niche_play as play
from . import niche_second as order
from .chain_catalog import require
from .ritual_trials import load
from .validation import verify_bundle

MODES = ("quiet", "whisper", "screened")

SPEAK = """        const warned=study.view.seen.some(v=>v.waiting);
        if(warned&&deal.signal&&deal.signal!=='quiet'){
          // A prearranged short warning on this same approach. The
          // signal contains no hidden initiative or target positions.
          const dice=[0,1].map(k=>face(deal.seed,6,'niche-whisper',head,k));
          const reach=(dice[0]+dice[1])*5;
          const alarm=study.checks.filter(c=>c.line&&c.distance<=reach).map(c=>c.id);
          // Everyone in the room had already been warned and in hiding.
          // The comparison never creates another turn or postpones initiative.
          const received=order.filter(id=>id!==head&&via.below[id].ready&&via.below[id].depth<=reach);
          const deny=deal.signal==='screened'&&alarm.length;
          const friends=deny?[]:received;
          report.message={dice,reach,alarm,received,friends,words:'ambush'};
          record('whisper',report.message);
        }
"""


def bind(parent, out, leader):
    tool = play.cap.old.road.old
    verify_bundle(parent, parent.name)
    files = tool.opened(parent)
    play.cap.change(
        files,
        play.BOOK,
        [
            (
                "        record('rim-decision',report);",
                SPEAK + "        record('rim-decision',report);",
            ),
            (
                "via.rim={lead:head,alert:report.study.view.seen.some(t=>t.waiting)};",
                "via.rim={lead:head,alert:report.study.view.seen.some(t=>t.waiting),friends:report.message?.friends??[]};",
            ),
        ],
    )
    play.cap.change(
        files,
        play.ARENA,
        [
            (
                "const knowsAmbush=i=>shaftState?.rim?.lead===ids[i]&&shaftState.rim.alert;",
                "const knowsAmbush=i=>shaftState?.rim?.alert&&(shaftState.rim.lead===ids[i]||shaftState.rim.friends.includes(ids[i]));",
            )
        ],
    )
    # Only change whether a warning goes out, never the decision to fight.
    key = "const x=during(q.seed,'1A',()=>run({...q,rim:{mode,policy}})).result;"
    play.cap.change(
        files,
        play.cap.LOG,
        [
            ("const key=mode+'-'+policy;", "const key=mode;"),
            (
                "const alternate=Object.entries(proof.arms).find",
                "const alternate=false&&Object.entries(proof.arms).find",
            ),
            (
                key,
                "const x=during(q.seed,'1A',()=>run({...q,signal:mode,rim:{mode:'embers',policy:'press'}})).result;",
            ),
        ],
    )
    if leader:
        play.cap.change(
            files,
            play.cap.LOG,
            [
                (
                    "const reached=result.trace.some(t=>t.type==='breach');",
                    "const reached=true;",
                )
            ],
        )
    (out / "programs").mkdir(parents=True, exist_ok=True)
    return tool.seal(out / "programs", files)


def requests(root):
    folders = {}
    paths = {}
    for stage in order.STAGES:
        for point in load(root, "inspected-" + stage)["views"]:
            if point["key"] not in ("embers-regular", "lead/embers-regular"):
                continue
            case = point["point"]["study"]
            if not any(g["waiting"] for g in case["view"]["seen"]):
                continue
            require(
                not case["found"] and case["warning"] and stage != "guard",
                "unverified opportunity",
            )
            if stage not in paths:
                paths[stage] = {
                    p.stem: p for p in (root / stage / "records").glob("*/*.gz")
                }
            source = paths[stage][point["leaf"]]
            parent = root / stage / "programs" / source.parent.name
            out = root / "alert" / stage
            key = stage, parent.name
            if key not in folders:
                folders[key] = bind(parent, out, stage == "roles")
            prog = folders[key]
            dest = play.address(out, prog, point["leaf"])
            initial = json.loads(gzip.decompress(source.read_bytes()))["arms"][
                "embers-regular"
            ]
            yield stage, point["leaf"], initial, dest, prog


def run(root, n):
    require(
        not root.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16,
        "outside workspace",
    )
    jobs = []
    for stage, leaf, initial, path, prog in requests(root):
        if path.exists():
            continue
        path.parent.mkdir(exist_ok=True, parents=True)
        q = {k: v for k, v in initial["q"].items() if k != "rim"}
        item = {
            "q": q,
            "file": str(path),
            "baseline": False,
            "arms": [[k, "press"] for k in MODES],
        }
        cmd = [
            *play.cap.runner.source.stone_days.NODE,
            str(prog / play.cap.runner.source.HARNESS),
            str(prog),
            "event",
            json.dumps([item]),
        ]
        jobs.append(
            Job(stage + leaf, cmd, timeout=240, env={"UV_THREADPOOL_SIZE": "1"})
        )
    print("warn before contact", len(jobs), flush=True)
    for j in run_jobs(jobs, n) if jobs else []:
        require(
            not j.timed_out
            and not j.error
            and not j.exitcode
            and not j.stdout_truncated,
            f"{j.key} {j.error} {j.stderr.decode(errors='replace')[:1640]}",
        )
    print("delivered", len(jobs), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
