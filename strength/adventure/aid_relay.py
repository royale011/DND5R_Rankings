"""What could an explicitly measured survey actually change after a paid report?"""

import argparse
import json
from pathlib import Path

from . import aid_edition as ed
from . import aid_horizon as roads
from . import relief_response as study
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, write
from .validation import digest, encode, verify_bundle

MODES = ("view", "grid")


def branch(work, base, mode):
    require(mode in MODES, "unknown survey condition")
    files = {k: (base / k).read_bytes() for k in verify_bundle(base, base.name)}
    files["aid_relay.mjs"] = (HERE / "aid_relay.mjs").read_bytes()
    files[
        "horizon_map.mjs"
    ] += b"\nexport const measure=(from,to)=>delta(coords.get(from),coords.get(to));\n"
    install(
        files,
        "storm_cove.mjs",
        [
            (
                "import {layout,checkpoint",
                "import {bindRelay} from './aid_relay.mjs';\nimport {measure,layout,checkpoint",
            ),
            (
                "const routeFor=id=>briefings.get(id)?.itinerary??vision.itinerary(id);",
                "const relay=bindRelay(h,vision,"
                + ("measure" if mode == "grid" else "null")
                + ",'project:surveyed-eye-course');\n    const routeFor=id=>briefings.get(id)?.itinerary??vision.itinerary(id)??relay.heard(id);",
            ),
            ("...vision.adapters],study:", "...vision.adapters,relay.send],study:"),
            (
                "survey:briefings.get(id)?.itinerary??(vision.itinerary(id)?{basis:'seen-via-eye'}:null)",
                "survey:briefings.get(id)?.itinerary??(vision.itinerary(id)?{basis:'seen-via-eye'}:relay.heard(id))",
            ),
            (
                "plans:table.report(),eye:",
                "plans:table.report(),relay:relay.report(),eye:",
            ),
        ],
    )
    install(
        files,
        "storm_cove_policy.mjs",
        [
            (
                "else takeSecond=scoutByEye(s,{turn,action,find});",
                """else {
      takeSecond=scoutByEye(s,{turn,action,find});
      if(takeSecond&&find(s.view('wizard'),'report-displacement'))action('wizard','report-displacement');
    }""",
            )
        ],
    )
    install(
        files,
        "verify.mjs",
        [
            (
                "import {observe}",
                "import {receipt} from './aid_relay.mjs';\nimport {observe}",
            ),
            (
                "if(!world.survey)assert.ok(role==='wizard'&&coveDay.eye.picture?.at<at",
                "assert.equal(world.survey,false);\n    assert.ok((role==='wizard'||role==='warlock'&&coveDay.relay?.at<at)&&coveDay.eye.picture?.at<at",
            ),
            (
                "witness:observe({game",
                "relay:receipt(events,coveDay,"
                + json.dumps(mode == "grid")
                + "),witness:observe({game",
            ),
        ],
    )
    return ed.seal(work, files)


def requests():
    jobs = []
    for q in roads.requests():
        if q["label"] not in ("locks-carried-rest-eye", "standard-carried-rest-eye"):
            continue
        field = dict(q["world"]["field"], study="eye")
        for variant in ("clear", "blocked", "rockfall", "missing"):
            world = dict(q["world"], field=field)
            if variant == "blocked":
                world["corridor"] = "blocked"
            if variant == "rockfall":
                world["landing"] = "rockfall"
            if variant == "missing":
                world["field"] = dict(field, book="lodging")
            jobs.append(dict(q, label=field["opening"] + "-" + variant, world=world))
    return jobs


def execute(work, workers):
    require(
        not work.is_relative_to(ROOT) and not (work / "relay.json").exists(),
        "external directory",
    )
    base = json.loads((work / "runs.json").read_bytes())
    jobs = requests()
    groups = {}
    for mode in MODES:
        for arm in ed.ARMS:
            f = branch(work, work / base["cases"]["seat-" + arm]["edition"], mode)
            key = mode + "-" + arm
            print(key, len(jobs), f.name, flush=True)
            rows = study.launch.jobs(
                [*study.launch.NODE, str(f / "verify.mjs"), str(f)], jobs, workers, 3
            )
            verify_bundle(f, f.name)
            write(work / (key + ".jsonl"), study.launch.lines(rows))
            groups[key] = {"edition": f.name, "records": digest(rows)}
    write(
        work / "relay.json",
        encode(
            {
                "schedule": digest(jobs),
                "parent": digest(base),
                "cases": groups,
                "rankEligible": False,
            }
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("--workers", type=int, default=1)
    arg = p.parse_args()
    execute(arg.work.resolve(), arg.workers)
