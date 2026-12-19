"""After a known failure, the same living scout can try a prepared sensor."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import wing_sensor as eye
from . import wing_transfer as survey
from . import wing_trials as bard
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

STRIDE = 32
FROM_SURVEY = (
    "storm_cove.mjs",
    "backup_scout.mjs",
    "contest_day.mjs",
    "storm.json",
    "storm.mjs",
    "dens_home.mjs",
    "wing_memory.mjs",
    "wing_form.mjs",
    "dens_foes.mjs",
    "dens_inbound.mjs",
    "wing_flight.mjs",
    "wing_mark.mjs",
    "wing_watch.mjs",
)
EDITS = ("cove_west_run.mjs", "wing_flight.mjs")


def patch(files):
    install(
        files,
        "wing_flight.mjs",
        [
            (
                "return { adapters: [marks.step,",
                """return { cancel(){
          assert.ok(form.wizard&&at(W)==='cove'&&able(W));
          if(form.active())world(()=>form.end());
        },adapters: [marks.step,""",
            ),
        ],
    )
    k = "cove_west_run.mjs"
    raw = files[k].decode()
    prefix = raw[: raw.index("  if(first.stop!")]
    files[k] = (
        prefix
        + """  const route=first.stop==='returned'?s.league.wingFlight.run(s,first):null;
  let retry=null;
  if(route&&['declined','back-without-view'].includes(route.outcome)&&
     route.location==='cove'&&route.hp>0&&route.before.known.includes('Arcane Eye')){
      const pilot=s.party.actors.find(x=>x.id==='wizard').actor;
      s.league.wingFlight.cancel();
      assert.ok(!pilot.con&&!pilot.temp&&pilot.hp===route.hp&&pilot.prepared.has('Arcane Eye'));
      const next=afterFirst(s,result,world,policy);
      assert.ok(next.stage==='arrived');
      assert.ok(s.league.add(s,W,null));
      world.situation.covered=world.b13Cover==='total';
      const last=finish(s,{...next,deadline:first.night},policy);
      const start=structuredClone({seed:world.seed,label,...first,next,last});
      retry=last.stage==='hand-contact'?complete(s,start,world.situation):{prior:start,after:null};
  }
  console.log(JSON.stringify({seed:world.seed,first,route,retry}));
}
"""
    ).encode()


def build(src, other, out):
    files = {k: (src / k).read_bytes() for k in verify_bundle(src, src.name)}
    verify_bundle(other, other.name)
    files.update({k: (other / k).read_bytes() for k in FROM_SURVEY})
    patch(files)
    return seal(out, files)


def schedule():
    for m, uid, native, cases in survey.schedule():
        group = []
        for role, arm, q in cases:
            if role != survey.roster.staff.AU or arm != "survey":
                continue
            req = deepcopy(q)
            req["world"]["situation"]["news"] = "share"
            group.append((role, "retry", req))
        yield m, uid, native, group


def protocol():
    return {
        "survey": digest(survey.protocol()),
        "sensor": digest(eye.protocol()),
        "script": sha((HERE / "wing_reserve.py").read_bytes()),
    }


def run(src, other, out, workers):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(src)
        and not out.is_relative_to(other)
        and not (out / "complete.json").exists(),
        "new work",
    )
    out.mkdir(exist_ok=True, parents=True)
    plan = protocol()
    if not (out / "plan.json").exists():
        write(out / "plan.json", encode(plan))
    require(encode(plan) == (out / "plan.json").read_bytes(), "plan")
    sa, aa = json.loads((src / "complete.json").read_bytes())
    sb, bb = json.loads((other / "complete.json").read_bytes())
    require(sa == plan["sensor"] and sb == plan["survey"], "parent")
    heads = []
    for (m, uid, native, cases), a, b in zip(schedule(), aa, bb, strict=True):
        require(a[0] == m and a[2:5] == b[2:5] and b[:3] == [m, uid, native], "seat")
        clone(src, out, a[3])
        engine = build(src / a[5], other / b[5], out)
        pins = []
        for i in range(0, len(cases), STRIDE):
            jobs = [q for _, _, q in cases[i : i + STRIDE]]
            dest = out / f"{engine.name}-{i}.json"
            if not dest.exists():
                rows = bard.jobs(engine, jobs, workers)
                write(dest, encode([digest(jobs), digest(rows), rows]))
            x, y, rows = json.loads(dest.read_bytes())
            require(
                x == digest(jobs) and y == digest(rows) and len(jobs) == len(rows),
                "lost attempt",
            )
            pins.append([x, y])
            print(m, i + len(rows), len(cases), flush=True)
        verify_bundle(engine, engine.name)
        heads.append([m, uid, native, a[3], a[5], b[5], engine.name, pins])
    write(out / "complete.json", encode([digest(plan), heads]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for k in ("sensor", "transfer", "out"):
        parser.add_argument(k, type=Path)
    parser.add_argument("--workers", type=int, default=1)
    a = parser.parse_args()
    run(a.sensor.resolve(), a.transfer.resolve(), a.out.resolve(), a.workers)
