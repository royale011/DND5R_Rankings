"""Continue every actual B12 fall, without counting repeated openings as new parties."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import bearing_trials as trials
from . import wing_ledger as old
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .treasury_transport import jobs
from .validation import digest, encode, verify_bundle

STRIDE = 32
NEW = ("bearing_fall.mjs",)
EDITS = ("wing_flight.mjs", "wing_watch.mjs", "wing_form.mjs", "cove_west_run.mjs")
ARMS = {"wait": (False, False), "fire": (True, False), "save": (False, True)}
FAMILIES = ("muster", "transfer", "posts")


def build(n, src, uid, out):
    files = {k: (src / uid / k).read_bytes() for k in verify_bundle(src / uid, uid)}
    if n != "muster":
        files.update({k: (HERE / k).read_bytes() for k in trials.edition.NEW})
        trials.edition.install_course(files)
    files.update({k: (HERE / k).read_bytes() for k in NEW})
    install(files, "wing_watch.mjs", [("    act,", "    posts,act,")])
    install(
        files,
        "wing_form.mjs",
        [
            (
                "    active,",
                """    lost(){assert.ok(!wizard&&!a.hp&&state.on);state.on=false;},
    active,""",
            ),
            (
                "if (!own(o.actorId, ch) || state || a.temp || !h.freeHand(W)) return [];",
                """if(state){
         if(wizard||state.on||!ready||o.actorId!==W||!able(W)||!leaseFor(W)||!channelFree(W,ch)||a.temp||!h.freeHand(W))return [];
       }else if(!own(o.actorId,ch)||a.temp||!h.freeHand(W))return [];""",
            ),
            (
                "      a.temp = wizard ?",
                "      if(state)leaseFor(W).movement=60;\n      a.temp = wizard ?",
            ),
        ],
    )
    install(
        files,
        "wing_flight.mjs",
        [
            (
                "import assert from",
                "import {aftermath}from './bearing_fall.mjs';\nimport assert from",
            ),
            (
                "    watch = keepWatch(h, form, world);",
                "    watch = keepWatch(h, form, world);\n  const aftermathRun=aftermath(h,form,watch,world);",
            ),
            (
                "  function run(s, first) {",
                (HERE / "bearing_resume.mjs").read_text()
                + "\n  function run(s, first) {",
            ),
            (
                "...form.adapters, hide, move, back, speak], run,",
                "...aftermathRun.adapters,...form.adapters, hide, move, back, speak], run,resume,",
            ),
        ],
    )
    insert = """  const route=structuredClone(s.league.wingFlight.run(s,first));
  const loss=s.league.wingFlight.resume(s,route,first);"""
    edits = [
        (
            "  const route=first.stop==='returned'?s.league.wingFlight.run(s,first):null;",
            insert,
        ),
        (
            "JSON.stringify({seed:world.seed,first,route",
            "JSON.stringify({seed:world.seed,first,loss,route",
        ),
    ]
    if n != "muster":
        edits.append(
            ("if(route?.picture?.report?.bearing)", "if(loss.picture?.report?.bearing)")
        )
    install(files, "cove_west_run.mjs", edits)
    return seal(out, files)


def schedule():
    for n in FAMILIES:
        meta, ids, pool = old.parse(trials.PRIOR, n)
        it = iter(ids)
        for (m, uid, nat, rows), header in zip(
            old.MODULES[n].schedule(), meta["info"][1], strict=True
        ):
            require(header[:3] == [m, uid, nat], "origin")
            chunk = []
            for role, arm, q in rows:
                j = next(it)[1]
                if j is None or pool[j]["outcome"] != "down":
                    continue
                for tag, (fire, save) in ARMS.items():
                    if save and pool[j]["i"] != 37:
                        continue
                    job = deepcopy(q)
                    job["world"]["situation"].update(
                        loss={"fire": fire, "saveFirst": save},
                        bearing=trials.CONFIG.copy(),
                    )
                    chunk.append((role, arm, tag, job))
            if chunk:
                yield n, m, header[-2], header[3], chunk
        require(next(it, None) is None, "unused study")


def protocol():
    return {
        "source": digest(trials.protocol()),
        "settings": ARMS,
        "pins": {
            n: sha((HERE / n).read_bytes())
            for n in (*NEW, "bearing_resume.mjs", "bearing_losses.py")
        },
    }


def run(src, out, workers):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(src)
        and not (out / "complete.json").exists(),
        "fresh destination",
    )
    out.mkdir(parents=True, exist_ok=True)
    plan = protocol()
    if not (out / "plan.json").exists():
        write(out / "plan.json", encode(plan))
    require(encode(plan) == (out / "plan.json").read_bytes(), "changed plan")
    heads = []
    for n, m, uid, native, chunk in schedule():
        clone(src / n, out, native)
        target = build(n, src / n, uid, out)
        stamps = []
        for i in range(0, len(chunk), STRIDE):
            group = chunk[i : i + STRIDE]
            qs = [x[-1] for x in group]
            dest = out / f"{target.name}-{i}.json"
            if not dest.exists():
                rs = jobs(target, qs, workers)
                write(dest, encode([digest(qs), digest(rs), rs]))
            a, b, data = json.loads(dest.read_bytes())
            require(
                a == digest(qs) and b == digest(data) and len(data) == len(qs),
                "lost continuation",
            )
            stamps.append([a, b])
            print(n, m, i + len(qs), len(chunk), flush=True)
        verify_bundle(target, target.name)
        heads.append([n, m, uid, native, target.name, stamps])
    write(out / "complete.json", encode([digest(plan), heads]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.source.resolve(), a.out.resolve(), a.workers)
