"""A scheduled responder at the meeting place. No injury-based sample selection."""

import argparse
import csv
import json
from pathlib import Path

from . import cavern_edition as parent
from . import cavern_trial as trial
from . import cavern_watch as monitor
from . import signal_ledger as frames
from . import tabletop_edition as earlier
from . import tabletop_source
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

PUBLIC = trial.PUBLIC.with_name("harbour-20261217")


def apply(files, ready=False):
    files["bearing_lane.mjs"] = (HERE / "harbour_lane.mjs").read_bytes()
    policy = "harbour_policy.mjs"
    files[policy] = (HERE / policy).read_bytes()
    library = (HERE / "harbour_party.js.inc").read_text("utf8")
    install(
        files,
        monitor.FILE,
        [
            (
                "import assert from",
                "import {observe,reach} from './harbour_policy.mjs';\nimport assert from",
            ),
            ("  const phase = () =>", library + "\n  const phase = () =>"),
            (
                "      known = j;",
                "      if(watchAt!==null)seen=false;\n      known = j;",
            ),
            ("    if (joined) sight();", "    if (joined) sight();\n    evaluate();"),
            (
                "      if (meet && arrived) return;",
                "      if (meet && arrived) return;\n      if(stay())return;",
            ),
            ("60:110) && known===null", "60:corner) && known===null"),
            ("    joined: () => joined,", "    incoming,joined: () => joined,"),
        ],
    )
    install(
        files,
        "signal_scene.mjs",
        [
            (
                "clash:radio.attack",
                "clash(t,i,source,id){radio.attack(t,i);aid.incoming(source,id);}",
            ),
            (
                "    fire.push({",
                "    if(id===S)aid.incoming(v.point,v.id);\n    fire.push({",
            ),
        ],
    )
    install(
        files,
        "bearing_alarm.mjs",
        [("clash(clock(),i);", "clash(clock(),i,v.point,v.id);")],
    )
    if ready:
        library = (HERE / "harbour_ready.js.inc").read_text("utf8")
        if ready in ("covered", "corner"):
            follow = (HERE / "harbour_follow.js.inc").read_text("utf8")
            v = {"plan": library.encode()}
            install(
                v,
                "plan",
                [
                    ("let reviewed = null;", "let reviewed = null,reviewAfter=null;"),
                    (
                        "  if (\n    withdrawn",
                        "  const retry=reviewAfter!==null && clock()>=reviewAfter;\n  if (\n    withdrawn",
                    ),
                    (
                        "    reviewed !== null ||",
                        "    (reviewed !== null && !retry) ||",
                    ),
                    ("  reviewed = clock();", "  reviewed = clock();reviewAfter=null;"),
                    (
                        "  const protectedSearch = !plan && concealed() && turn.movement === actor.p.speed && action && voice;",
                        follow,
                    ),
                    ("    op: 'plan',", "    op: 'plan', retry,screened,"),
                ],
            )
            library = v["plan"].decode()
        install(
            files,
            monitor.FILE,
            [
                ("function evaluate() {", library + "\nfunction evaluate() {"),
                ("    evaluate();", ""),
                (
                    "      if(stay())return;",
                    "      if(stay())return;\n      assistance(v);",
                ),
                ("      if(watchAt!==null)seen=false;", "      seen=false;"),
                (
                    "    if (able(S) && !prone) {",
                    """    if (able(S) && !prone) {
      if(j>=M && watchAt!==null && !bark.some(e=>e.op==='clear-post'))
         bark.push({op:'clear-post',at:clock(),from:i,found:j});""",
                ),
            ],
        )
    if ready == "corner":
        files["harbour_optics.mjs"] = (HERE / "harbour_optics.mjs").read_bytes()
        install(files, "bearing_lane.mjs", [("function cut(", "export function cut(")])
        install(
            files,
            monitor.FILE,
            [("from './bearing_lane.mjs';", "from './harbour_optics.mjs';")],
        )
        install(
            files,
            "signal_scene.mjs",
            [
                (
                    "import { lane } from './bearing_lane.mjs';",
                    "import {lane,shield}from './harbour_optics.mjs';",
                ),
                (
                    "    const base = bird ?",
                    "    const cover=v.post==='cave'?shield(v.point,track[i],i):0;assert.notEqual(cover,null);\n    const base = cover + (bird ?",
                ),
                (" : 10 + a.p.stat[1];", " : 10 + a.p.stat[1]);"),
                ("      base,\n      prone,", "      base,cover,\n      prone,"),
            ],
        )
    return files


def manifest(prior, ready=False):
    files = earlier.assemble(tabletop_source.inputs("scout"), "scout")
    (archive,) = frames.values(parent.PARENT.read_bytes())
    files.update(parent.apply({k: v.encode() for k, v in archive.items()}))
    need = {
        k: files[k] for k in (monitor.FILE, "signal_scene.mjs", "bearing_alarm.mjs")
    }
    require(all(sha(b) == prior[n] for n, b in need.items()), "unverified post source")
    return {**prior, **{n: sha(b) for n, b in apply(need, ready).items()}}


def engines(ready=False):
    source = parent.prior()
    for m, _, native, uid, _ in parent.info():
        prev = parent.manifest(source[uid])
        yield m, native, digest(prev), digest(manifest(prev, ready))


PROFILES = ("wall", "bend", "aid", "pursue")


def openings():
    source = trial.PUBLIC / "cases.csv"
    require(
        sha(source.read_bytes())
        == json.loads((trial.PUBLIC / "summary.json").read_bytes())["files"][
            "cases.csv"
        ],
        "wrong exposure",
    )
    active = {}
    with source.open(encoding="utf-8-sig") as f:
        for x in csv.DictReader(f):
            if x["arm"] not in monitor.ARMS | {"quiet"} or not int(x["alert"]):
                continue
            key = tuple(x[n] for n in ("grid", "team", "seat", "plan")) + (
                int(x["seed"]),
                x["arm"],
            )
            require(key not in active, "duplicate opening")
            active[key] = bool(int(x["entered"]))
    return active


def schedule(ready=False):
    active = openings()
    for m, _, _, g in trial.base.schedule("scout"):
        jobs = []
        for job in g:
            for arm in (
                "ordinary",
                "quiet",
                "private",
                "private-first",
                "first",
                "open",
                "open-first",
            ):
                key = monitor.key(m, arm, job)
                if key not in active:
                    continue
                active.pop(key)
                method, style = monitor.factor.MATRIX.get(arm, ("ordinary", "standard"))
                for name in (
                    (ready,)
                    if ready in ("covered", "corner")
                    else ("ready", "reserve")
                    if ready
                    else PROFILES
                ):
                    j = trial.variant(job, method)
                    cfg = j[-1]["world"]["situation"]
                    cfg["signal"]["style"] = style
                    cfg["rendezvous"] = name
                    jobs.append(((*key, name), j))
        yield m, jobs
    require(not active, "missing alarm")


def run(source, out, workers, ready=False):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(source)
        and not (out / "complete.json").exists(),
        "fresh external output",
    )
    out.mkdir(exist_ok=True, parents=True)
    stamp = []
    for (m, native, uid, new), (mode, roster) in zip(
        engines(ready), schedule(ready), strict=True
    ):
        require(mode == m, "unmatched grid")
        trial.clone(source, out, native)
        previous = verify_bundle(source / uid, uid)
        program = seal(
            out, apply({n: (source / uid / n).read_bytes() for n in previous}, ready)
        )
        require(program.name == new, "engine drift")
        pages = []
        for i in range(0, len(roster), 32):
            batch = roster[i : i + 32]
            qs = [j[-1] for _, j in batch]
            path = out / f"{new}-{i}.json"
            if not path.exists():
                rs = trial.jobs(program, qs, workers)
                write(path, encode([digest(qs), digest(rs), rs]))
            a, b, r = json.loads(path.read_bytes())
            require(
                len(r) == len(qs) and a == digest(qs) and b == digest(r), "stale page"
            )
            pages.append([a, b])
            print(m, i + len(r), len(roster), flush=True)
        verify_bundle(program, new)
        stamp.append([m, uid, new, pages])
    write(out / "complete.json", encode(stamp))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--ready", action="store_true")
    parser.add_argument("--covered", action="store_true")
    parser.add_argument("--corner", action="store_true")
    a = parser.parse_args()
    run(
        a.source.resolve(),
        a.out.resolve(),
        a.workers,
        "corner" if a.corner else "covered" if a.covered else a.ready,
    )
