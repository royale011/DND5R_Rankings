"""Charge the Wizard's actual scouting trip and transmit only a fresh observation."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import dens_repair as repair
from . import grasp_field as starts
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

NEW = (*repair.NEW, "dens_news.mjs")
EDITS = (
    "perch_day.mjs",
    "treasury_finish.mjs",
    "treasury_track.mjs",
    "cove_eye.mjs",
    "cove_west_run.mjs",
    "vigil_sequence.mjs",
    "vigil_relay.mjs",
)
ARMS = ("ended", "silent", "share")
ORIGIN = starts.base.PUBLIC
PUBLIC = ORIGIN.with_name("dens-news-20261216")


def build(src, out, uid, native):
    clone(src, out, native)
    files = {k: (src / uid / k).read_bytes() for k in verify_bundle(src / uid, uid)}
    repair.attach(files)
    files["dens_news.mjs"] = (HERE / "dens_news.mjs").read_bytes()
    files["treasury_finish.mjs"] = (HERE / "treasury_finish.mjs").read_bytes()
    install(
        files,
        "treasury_finish.mjs",
        [
            (
                "  if (!study.prepared) return end('no-eye');",
                """  if (!study.prepared) return end('no-eye');
  if(policy.inspect) assert.ok(use(courier,'compare-sapphire'));""",
            )
        ],
    )
    install(
        files,
        "cove_west_run.mjs",
        [
            (
                "  assert.ok(s.league.add(s,W,null));",
                """  if(next.stage!=='arrived'){
    console.log(JSON.stringify({prior:{seed:world.seed,label,...first,next},after:null}));continue;
  }
  assert.ok(s.league.add(s,W,null));""",
            )
        ],
    )
    install(
        files,
        "perch_day.mjs",
        [
            (
                "  aid = s.league.coast.resolve(s,()=>{});",
                """  s.league.vigil.endWatch();
  aid = s.league.coast.resolve(s,()=>{});""",
            )
        ],
    )
    install(
        files,
        "cove_eye.mjs",
        [
            (
                "    visit,adapters:",
                "    endWatch(){if(sensor?.status==='watching')finish('observation-complete');},visit,adapters:",
            ),
            (
                "      finish('visualized');",
                """      if(h.reachInput.situation.news==='ended')finish('visualized');
      else sensor.status='watching';""",
            ),
        ],
    )
    install(
        files,
        "vigil_sequence.mjs",
        [
            (
                "  assert.equal(recommended,rider);",
                """  assert.ok(rider===recommended || rider==='cleric'&&v.field.guard);""",
            )
        ],
    )
    install(
        files,
        "vigil_relay.mjs",
        [
            (
                "      ready = r.payload;",
                "      ready=r.payload;h.day.watch.endWatch();",
            ),
            (
                "    rider:W,eligible,",
                "    endWatch:()=>world(()=>h.day.watch.endWatch()),rider:W,eligible,",
            ),
            (
                "import assert",
                "import {report as sightReport,passenger} from './dens_news.mjs';\nimport assert",
            ),
            (
                "          destination: defender.location(),",
                """          sight:sightReport(h,b(),defender,ctx.actionId),
          destination: defender.location(),""",
            ),
            (
                "inside ? places[to].slice(0,list.length) :",
                "inside ? passenger(rule,to,clock(),ready.sight.message) :",
            ),
        ],
    )
    return seal(out, files)


def schedule():
    heads = json.loads((ORIGIN / "inputs.json").read_bytes())["heads"]["field"]
    for (m, ref, _, native, cases), (g, side, _, uid, _) in zip(
        starts.schedule(), heads, strict=True
    ):
        require(m == g and ref == side, "different seats")
        if ref:
            continue
        jobs = []
        for _, role, _, plan, original in cases:
            if plan != "step":
                continue
            for passenger in ("wizard", "guard"):
                for name in ARMS:
                    q = deepcopy(original)
                    sit = q["world"]["situation"]
                    sit.pop("packet")
                    sit["grasp"]["guard"] = passenger == "guard"
                    sit["news"] = name
                    jobs.append((passenger, name, q))
        yield m, uid, native, jobs


def protocol():
    return {
        n: sha((HERE / n).read_bytes())
        for n in (*NEW, "treasury_finish.mjs", "dens_news.py")
    }


def run(src, out, workers):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(src)
        and not (out / "complete.json").exists(),
        "external work",
    )
    out.mkdir(exist_ok=True, parents=True)
    spec = protocol()
    if not (out / "plan.json").exists():
        write(out / "plan.json", encode(spec))
    require((out / "plan.json").read_bytes() == encode(spec), "different plan")
    heads = []
    for m, uid, native, cases in schedule():
        program = build(src, out, uid, native)
        pins = []
        for i in range(0, len(cases), 48):
            jobs = [q for _, _, q in cases[i : i + 48]]
            dest = out / f"{program.name}-{i}.json"
            if not dest.exists():
                rows = repair.edge.io.jobs(program, jobs, workers)
                write(dest, encode([digest(jobs), digest(rows), rows]))
            a, b, rows = json.loads(dest.read_bytes())
            require(
                len(jobs) == len(rows) and digest(jobs) == a and digest(rows) == b,
                "incomplete program",
            )
            pins.append([a, b])
            print(m, i + len(rows), len(cases), flush=True)
        verify_bundle(program, program.name)
        heads.append([m, uid, program.name, pins])
    write(out / "complete.json", encode([digest(spec), heads]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.source.resolve(), a.out.resolve(), a.workers)
