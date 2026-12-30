"""Matched local non-intervention after spotting an owl. Never waive B12."""

import argparse
import json
from pathlib import Path

from . import bearing_posts as hostile
from . import bearing_trials as base
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .treasury_transport import jobs
from .validation import digest, encode, verify_bundle

STRIDE = 32
FEED = (
    "cove_eye.mjs",
    "dens_eye.mjs",
    "dens_news.mjs",
    "treasury_track.mjs",
    "perch_day.mjs",
    "vigil_relay.mjs",
)
NEW = ("wing_mend.mjs", "bearing_eye.mjs", "dens_news.mjs", "dens_eye.mjs")
EDITS = (
    "wing_flight.mjs",
    "cove_west_run.mjs",
    "contest_day.mjs",
    "cove_eye.mjs",
    "treasury_track.mjs",
    "perch_day.mjs",
    "vigil_relay.mjs",
)


def build(src, uid, other, out):
    files = {k: (src / uid / k).read_bytes() for k in verify_bundle(src / uid, uid)}
    verify_bundle(other, other.name)
    # Keep the verified live view, pillar clearance and expiry of the sensor
    # if and only if the fallback actually casts it. An ordinary report
    # cannot supply a live target square.
    files.update({k: (other / k).read_bytes() for k in FEED})
    files["wing_mend.mjs"] = (HERE / "wing_mend.mjs").read_bytes()
    files["bearing_eye.mjs"] = (other / "treasury_finish.mjs").read_bytes()
    install(
        files,
        "contest_day.mjs",
        [
            (
                "import assert",
                "import {treatment}from './wing_mend.mjs';\nimport assert",
            ),
            (
                "const wingFlight=fieldTrip(h,world,recon);",
                "const wingFlight=fieldTrip(h,world,recon);const wingCare=treatment(h);",
            ),
            ("wingFlight,homeward:", "mend:wingCare.run,wingFlight,homeward:"),
            (
                "adapters: [...wingFlight.adapters",
                "adapters: [...wingCare.adapters,...wingFlight.adapters",
            ),
        ],
    )
    install(
        files,
        "wing_flight.mjs",
        [
            (
                "  function observe() {",
                """  const noticed=[];
  function note(post){
    if(!noticed.some(v=>v.post===post&&v.dir===direction))
      noticed.push({post,at:clock(),dir:direction,i});
  }
  function observe() {""",
            ),
            ("if (alert) reason = alert;", "if(alert)note(alert);"),
            (
                "if (clear(g, p) && dc <=",
                "if (clear(g,p) && (incoming&&noticed.length?0:dc) <=",
            ),
            ("reason = 'B6';", "note('B6');"),
            ("        peek,", "        noticed,peek,"),
        ],
    )
    install(
        files,
        "cove_west_run.mjs",
        [
            (
                "import {afterFirst}",
                "import {afterFirst as survey}from './bearing_eye.mjs';\nimport {afterFirst}",
            ),
            (
                "  let visit=null;",
                """  let visit=null,care=null;
  const retry=route?.outcome==='back-without-view'&&route.hp>0&&
     route.location==='cove'&&route.before.known.includes('Arcane Eye');
  if(retry&&route.hp<route.before.hp)care=s.league.mend(s);""",
            ),
            (
                "if(route?.picture?.report?.bearing){",
                "if(retry||route?.picture?.report?.bearing){",
            ),
            (
                "const next=afterFirst(s,result,world,policy);",
                "const next=(retry?survey:afterFirst)(s,result,world,policy);",
            ),
            (
                "JSON.stringify({seed:world.seed,first,route,visit})",
                "JSON.stringify({seed:world.seed,first,route,visit,care})",
            ),
        ],
    )
    return seal(out, files)


def schedule():
    heads = json.loads((base.PRIOR / "transfer.json").read_bytes())[0]["info"][1]
    plans = iter(hostile.schedule())
    for h in heads:
        combined = []
        for _ in range(2):
            _n, m, _uid, joined, chunk = next(plans)
            require([m, joined] == [h[0], h[3]], "different crew")
            combined.extend(
                (seat, arm, "pass", q)
                for seat, arm, label, q in chunk
                if label == "escape"
            )
        yield "transfer", h[0], h[-2], h[3], combined
    require(next(plans, None) is None, "orphan contacts")


def protocol():
    return {
        "hostile": digest(hostile.protocol()),
        "file": sha((HERE / "bearing_passage.py").read_bytes()),
        "treatment": sha((HERE / "wing_mend.mjs").read_bytes()),
    }


def run(src, care, out, workers):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(src)
        and not out.is_relative_to(care)
        and not (out / "complete.json").exists(),
        "fresh path",
    )
    out.mkdir(parents=True, exist_ok=True)
    plan = protocol()
    if not (out / "plan.json").exists():
        write(out / "plan.json", encode(plan))
    require((out / "plan.json").read_bytes() == encode(plan), "changed plan")
    heads = []
    originals = json.loads((base.PRIOR / "care.json").read_bytes())[0]["info"][1]
    for (n, m, uid, native, rows), upper, initial in zip(
        schedule(),
        json.loads((src / "complete.json").read_bytes())[1],
        originals,
        strict=True,
    ):
        require(
            upper[:4] == [n, m, uid, native]
            and initial[0] == m
            and initial[3] == native,
            "roster drift",
        )
        clone(src, out, native)
        target = build(src, upper[-2], care / initial[-2], out)
        pins = []
        for i in range(0, len(rows), STRIDE):
            pending = [j[-1] for j in rows[i : i + STRIDE]]
            file = out / f"{target.name}-{i}.json"
            if not file.exists():
                res = jobs(target, pending, workers)
                write(file, encode([digest(pending), digest(res), res]))
            a, b, rs = json.loads(file.read_bytes())
            require(
                a == digest(pending) and b == digest(rs) and len(rs) == len(pending),
                "different controls",
            )
            pins.append([a, b])
            print(m, i + len(rs), flush=True)
        heads.append([n, m, uid, native, upper[-2], initial[-2], target.name, pins])
    write(out / "complete.json", encode([digest(plan), heads]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("care", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.source.resolve(), a.care.resolve(), a.out.resolve(), a.workers)
