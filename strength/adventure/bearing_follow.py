"""Connect the higher return, actual drop, and subsequent post contact.

Use the verified child editions for the same crew and ruler. Both the
original 5-foot flight and its original fall remain individually replayable.
"""

import argparse
import json
from pathlib import Path

from . import bearing_height as high
from . import bearing_losses as low
from . import bearing_posts as alert
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .treasury_transport import jobs
from .validation import digest, encode, verify_bundle

STRIDE = low.STRIDE
EDITS = (
    "wing_watch.mjs",
    "wing_flight.mjs",
    "bearing_fall.mjs",
    "contest_day.mjs",
    "cove_west_run.mjs",
)


def extras():
    active = alert.added("transfer")
    return {k: active[k] for k in alert.NEW}


def falls():
    k = "bearing_fall.mjs"
    files = {k: (HERE / k).read_bytes()}
    install(
        files,
        k,
        [
            ("  let prone = false,", "  let climb=5;\n  let prone = false,"),
            ("t().moved >= 5", "t().moved >= climb"),
            ("t().moved += 5;", "t().moved += climb;"),
            (
                "    stood = lift = null;",
                "    climb=r.i>=18&&r.i<=35?10:5;\n    stood = lift = null;",
            ),
            ("[p[0], p[1], 5]", "[p[0], p[1], climb]"),
            (
                "    if (wet) burn(0);",
                """    if(climb>=10){
        const face=roll('bearing/fall',6);
        down('impact',{face},()=>damage(face));
      }
      if (wet) burn(0);""",
            ),
        ],
    )
    return files[k]


def build(src, uid, other, out):
    files = {k: (src / uid / k).read_bytes() for k in verify_bundle(src / uid, uid)}
    verify_bundle(other, other.name)
    files.update(extras())
    files["bearing_fall.mjs"] = falls()
    files["wing_watch.mjs"] = (other / "wing_watch.mjs").read_bytes()
    install(files, "wing_watch.mjs", [("    act,", "    posts,act,")])
    install(
        files,
        "contest_day.mjs",
        [("fieldTrip(h,world,recon)", "fieldTrip(h,world,recon,shield)")],
    )
    raw = (other / "wing_flight.mjs").read_text()
    altitude = raw[
        raw.index("  function pointAt(j,bird)") : raw.index("  const form = forms(h),")
    ]
    escape = (
        (HERE / "bearing_escape.mjs")
        .read_text()
        .replace(
            "course: course.report(s)",
            "course:typeof course==='undefined'?null:course.report(s)",
        )
        .replace("assert.ok(picture.report.bearing);", "")
        .replace(
            "  h.day.receiveWalk(picture.report);",
            "  if(picture.report.bearing)h.day.receiveWalk(picture.report);",
        )
    )
    install(
        files,
        "wing_flight.mjs",
        [
            ("import { pointAt, order }", "import { pointAt as lower, order }"),
            (
                "export function fieldTrip(h, world, recon) {",
                "import {alarm}from './bearing_alarm.mjs';\nexport function fieldTrip(h, world, recon, shield) {\n"
                + altitude,
            ),
            ("keepWatch(h, form, world);", "keepWatch(h,form,world,pointAt);"),
            (
                "  function observe() {",
                "  const alert=alarm(h,form,world,shield,()=>i);\n  function observe() {\n    if(alert.active())return alert.cross();",
            ),
            ("(!dc && (i > 45", "(!alert.active() && !dc && (i > 45"),
            ("  function run(s, first) {", escape + "\n  function run(s, first) {"),
            ("speak], run,resume,", "speak], run,escape,resume,"),
        ],
    )
    install(
        files,
        "cove_west_run.mjs",
        [
            (
                "  const loss=s.league.wingFlight.resume(s,route,first);",
                """  const loss=structuredClone(s.league.wingFlight.resume(s,route,first));
  if(loss.status==='seen-out-B6'){
    const state={i:51,location:loss.where,outcome:loss.status};
    loss.exit=s.league.wingFlight.escape(s,state,first);
  }""",
            )
        ],
    )
    if "wing_mark.mjs" in files:
        install(
            files,
            "cove_west_run.mjs",
            [
                (
                    "if(loss.picture?.report?.bearing)",
                    "if((loss.exit??loss).picture?.report?.bearing)",
                )
            ],
        )
    return seal(out, files)


def schedule():
    for n, m, source, native, chunk in low.schedule():
        yield n, m, source, native, [row for row in chunk if row[2] != "save"]


def protocol():
    return {
        "loss": digest(low.protocol()),
        "upper": digest(high.protocol()),
        "alarm": digest(alert.protocol()),
        "file": sha((HERE / "bearing_follow.py").read_bytes()),
    }


def run(source, out, workers, *, upper=False):
    require(
        not out.is_relative_to(ROOT)
        and (not out.is_relative_to(source) or (not upper and out == source / "follow"))
        and not (out / "complete.json").exists(),
        "fresh external directory",
    )
    out.mkdir(exist_ok=True, parents=True)
    plan = high.protocol() if upper else protocol()
    if not (out / "plan.json").exists():
        write(out / "plan.json", encode(plan))
    require((out / "plan.json").read_bytes() == encode(plan), "changed plan")
    if not upper:
        inputs = {}
        for section, program in (("loss", low), ("upper", high)):
            check, headers = json.loads(
                (source / section / "complete.json").read_bytes()
            )
            require(check == digest(program.protocol()), "changed predecessor")
            for family, m, uid, native, engine, _ in headers:
                inputs[section, m, family] = (uid, native, engine)
    heads = []
    for n, m, uid, native, rows in high.schedule() if upper else schedule():
        if upper:
            clone(source / n, out, native)
            engine = high.build(source / n, uid, out)
            head = [n, m, uid, native, engine.name]
        else:
            clone(source / "loss", out, native)
            original, joined, lo = inputs["loss", m, n]
            _, joined2, hi = inputs["upper", m, "transfer"]
            require(
                (uid, native, native) == (original, joined, joined2), "foreign party"
            )
            engine = build(source / "loss", lo, source / "upper" / hi, out)
            head = [n, m, uid, native, lo, hi, engine.name]
        stride = high.STRIDE if upper else STRIDE
        stamps = []
        for i in range(0, len(rows), stride):
            qs = [j[-1] for j in rows[i : i + stride]]
            path = out / f"{engine.name}-{i}.json"
            if not path.exists():
                rs = jobs(engine, qs, workers)
                write(path, encode([digest(qs), digest(rs), rs]))
            a, b, results = json.loads(path.read_bytes())
            require(
                a == digest(qs) and b == digest(results) and len(results) == len(qs),
                "prefix mismatch",
            )
            stamps.append([a, b])
            print(n, m, i + len(qs), len(rows), flush=True)
        verify_bundle(engine, engine.name)
        heads.append([*head, stamps])
    write(out / "complete.json", encode([digest(plan), heads]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--upper", action="store_true")
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.source.resolve(), a.out.resolve(), a.workers, upper=a.upper)
