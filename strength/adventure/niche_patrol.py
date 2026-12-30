"""Pressure control: a real wolf checks a sound before either side is exposed."""

import json
import sys
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import niche_play as main
from . import niche_role as rotation
from .chain_catalog import require
from .ritual_trials import load
from .validation import verify_bundle

PROBE = (("listen", "regular"), ("embers", "regular"))
MOVE = """      const ambient=observe({seed:deal.seed,listen:deal.listen,noise:via.noise,glow:via.glow,
         contact:s.now,external:npc.interior().warned||trip.threat==='overdue'});
      const alarm=ambient.traces.find(t=>t.heard&&t.id==='Ripper'&&s.now-t.when>=6);
      if(alarm&&!ambient.warned&&via.shade){
        const trip=npc.inspectNoise(alarm.when,s.now);
        if(trip)record('inspect-noise',{...trip,source:alarm.kind});
      }
"""
MOVE_WOLF = """    inspectNoise(heard,now){
      const wolf=fighters('h8').find(r=>r.id==='Ripper'&&!r.out);
      if(!wolf||roomState.warned||deal.alert||now-heard<6)return null;
      // Follow the approach side. No step on the fire or on the mouth,
      // no knowledge of hidden PCs or even who caused the disturbance.
      const path=[wolf.xy.slice(),[22,14],[21,13],[20,12],[20,11]];
      let used=0,d=0,prior=path[0];
      for(const p of path.slice(1)){
        need(data.floor.h8.some(q=>!distCell(q,p))&&distCell(p,prior)===1&&distCell(p,pit)>0&&
           !fighters('h8').some(r=>r!==wolf&&!distCell(p,r.xy)),'invalid investigation');
        used+=measure(deal.grid,prior,p,d);
        if(p[0]!==prior[0]&&p[1]!==prior[1])d++;
        prior=p;
      }
      need(used<=wolf.e.m.speed,'too far');
      wolf.xy=prior.slice();
      return {path,used,heard,arrival:heard+6,speed:wolf.e.m.speed};
    },
"""


def targets(folder, base):
    study = load(folder, "inspected-" + base)
    found = set()
    for t in study["views"]:
        if t["key"] != ("lead/listen-regular" if base == "roles" else "listen-regular"):
            continue
        v = t["point"]
        s = v["study"]
        c = s["cues"]
        if s["warning"] or c["warned"]:
            continue
        if any(g["id"] == "Ripper" for g in s["checks"]) and any(
            h["heard"] and v["from"] - h["when"] >= 6 for h in c["traces"]
        ):
            found.add(t["leaf"])
    return found


def packages(home, folder, base):
    keys = targets(folder, base)
    origin = folder / base
    gen = rotation if base == "roles" else main
    all_inputs = (
        rotation.choose(home) if base == "roles" else main.select(home, "sample")
    )
    for label, path, phase, inputs in all_inputs:
        chosen = {k: x for k, x in inputs.items() if k in keys}
        if not chosen:
            continue
        keys.difference_update(chosen)
        parent = gen.assemble(path, phase, origin)
        verify_bundle(parent, parent.name)
        old = main.cap.old.road.old
        files = old.opened(parent)
        main.cap.change(
            files,
            main.BOOK,
            [("      const assess=deal.rim;", MOVE + "      const assess=deal.rim;")],
        )
        main.cap.change(
            files, main.ARENA, [("    rimState:()=>", MOVE_WOLF + "    rimState:()=>")]
        )
        out = folder / ("wolf-" + base)
        (out / "programs").mkdir(parents=True, exist_ok=True)
        yield (label, phase, chosen, parent, out, old.seal(out / "programs", files))
    require(not keys, "no approach")


def run(source, root, workers):
    require(
        not root.resolve().is_relative_to(ROOT.resolve()) and 1 <= workers <= 16,
        "scratch",
    )
    jobs = []
    for base in ("sample", "roles"):
        for label, phase, rows, parent, out, prog in packages(source, root, base):
            cmd = [
                *main.cap.runner.source.stone_days.NODE,
                str(prog / main.cap.runner.source.HARNESS),
                str(prog),
                "event",
            ]
            for k, x in rows.items():
                dest = main.address(out, prog, k)
                dest.parent.mkdir(exist_ok=True, parents=True)
                if dest.exists():
                    continue
                q = x["q"] if base == "sample" else dict(x["q"], nicheLead="rogue")
                arg = {"q": q, "file": str(dest), "baseline": True, "arms": PROBE}
                jobs.append(
                    Job(
                        base + k,
                        [*cmd, json.dumps([arg])],
                        timeout=360,
                        env={"UV_THREADPOOL_SIZE": "1"},
                    )
                )
            print("approach", base, label, len(rows), len(jobs), flush=True)
    for i in range(0, len(jobs), 144):
        for t in run_jobs(jobs[i : i + 144], workers):
            require(
                not t.timed_out
                and not t.error
                and t.exitcode == 0
                and not t.stdout_truncated,
                f"{t.key} {t.error} {t.stderr.decode(errors='replace')[:1200]}",
            )
        print("completed", min(i + 144, len(jobs)), len(jobs), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
