"""Post-only interception. Keep the guide, all original turns and the cost of returning."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import bearing_trials as trials
from . import wing_ledger as old
from . import wing_staff as staff
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .treasury_transport import jobs
from .validation import digest, encode, verify_bundle

NEW = ("bearing_alarm.mjs", "bearing_lane.mjs", "dens_guards.mjs")
EDITS = ("contest_day.mjs", "cove_west_run.mjs", "dens_home.mjs")
STRIDE = 32
ARMS = {"escape": True, "reserve": False}


def added(n):
    src = {k: (HERE / k).read_bytes() for k in (*trials.edition.NEW, *NEW)}
    install(src, "dens_guards.mjs", [("const profiles =", "export const profiles =")])
    return src


def build(n, src, uid, out):
    files = {k: (src / uid / k).read_bytes() for k in verify_bundle(src / uid, uid)}
    files.update(added(n))
    if n == "care":
        k = "wing_flight.mjs"
        raw = files[k].decode()
        files[k] = (
            raw[: raw.index("  return { cancel(){")]
            + "  return { adapters: [marks.step,"
            + raw.split("},adapters: [marks.step,", 1)[1]
        ).encode()
    trials.edition.install_course(files)
    install(
        files,
        "dens_home.mjs",
        [("backEdges = [17, 30]", "backEdges = [17, 30, 66, 98, 100, 101]")],
    )
    install(
        files,
        "contest_day.mjs",
        [("fieldTrip(h,world,recon)", "fieldTrip(h,world,recon,shield)")],
    )
    install(
        files,
        "wing_flight.mjs",
        [
            (
                "export function fieldTrip(h, world, recon) {",
                "import {alarm}from './bearing_alarm.mjs';\nexport function fieldTrip(h, world, recon, shield) {",
            ),
            (
                "  function observe() {",
                "  const alert=alarm(h,form,world,shield,()=>i);\n  function observe() {\n    if(alert.active())return alert.cross();",
            ),
            ("(!dc && (i > 45", "(!alert.active() && !dc && (i > 45"),
            (
                "course.leg(ctx.actionId,i);",
                "if(!alert.active())course.leg(ctx.actionId,i);",
            ),
            (
                "  function run(s, first) {",
                (HERE / "bearing_escape.mjs").read_text()
                + "\n  function run(s, first) {",
            ),
            ("speak], run, active:", "speak], run, escape, active:"),
        ],
    )
    ins = """  const route=structuredClone(s.league.wingFlight.run(s,first));
  const escape=s.league.wingFlight.escape(s,route,first);
  let visit=null,care=null;
  if(escape.status==='reported'||escape.status==='ready'){
    if(escape.status==='ready'&&escape.hp<route.before.hp)care=s.league.mend(s);
    const next=afterFirst(s,result,world,policy);
    assert.equal(next.stage,'arrived');
    assert.ok(s.league.add(s,W,null));
    world.situation.covered=world.b13Cover==='total';
    const last=finish(s,{...next,deadline:first.night},policy);
    const prefix=structuredClone({seed:world.seed,label,...first,next,last});
    visit=last.stage==='hand-contact'?complete(s,prefix,world.situation):{prior:prefix,after:null};
  }
  console.log(JSON.stringify({seed:world.seed,first,route,escape,care,visit}));
}
"""
    k = "cove_west_run.mjs"
    before = files[k].decode()
    files[k] = (before[: before.index("  const route=first.stop===")] + ins).encode()
    return seal(out, files)


def schedule():
    prev, table, pool = old.parse(trials.PRIOR, "transfer")
    joined = json.loads((trials.PRIOR / "care.json").read_bytes())[0]
    ids = iter(table)
    for (m, uid, nat, group), h, c in zip(
        trials.source.schedule(), prev["info"][1], joined["info"][1], strict=True
    ):
        require(h[:3] == [m, uid, nat] and c[:4] == h[:4], "changed staffing")
        groups = {"transfer": [], "care": []}
        for role, arm, q in group:
            j = next(ids)[1]
            if j is None or not pool[j]["outcome"].startswith("seen-"):
                continue
            wizard = role == staff.AU
            for label, shield in ARMS.items():
                if not wizard and not shield:
                    continue
                task = deepcopy(q)
                cfg = task["world"]["situation"]
                cfg.update(bearing=trials.CONFIG.copy(), alarm={"shield": shield})
                if wizard:
                    cfg.update(treat=1, news="share")
                groups["care" if wizard else "transfer"].append(
                    (role, arm, label, task)
                )
        for n, source in (("transfer", h), ("care", c)):
            yield n, m, source[-2], source[3], groups[n]
    require(next(ids, None) is None, "unpaired case")


def protocol():
    return {
        "source": digest(trials.protocol()),
        "settings": ARMS,
        "pins": {
            n: sha((HERE / n).read_bytes())
            for n in (*NEW, "bearing_escape.mjs", "bearing_posts.py")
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
