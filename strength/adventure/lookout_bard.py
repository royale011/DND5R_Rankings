"""Apply the identical B6 clock to the substitute team's actual scout."""

import argparse
import csv
import json
from copy import deepcopy
from pathlib import Path

from . import dens_entry, wing_trials
from . import lookout_trials as watch
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .treasury_transport import jobs
from .validation import digest, encode, verify_bundle

STRIDE = 32
NEW = watch.edition.NEW
EDITS = ("dens_home.mjs", "dens_board.mjs", "dens_inbound.mjs", "cove_west_run.mjs")


def extras():
    files = watch.edition.extras()
    install(
        files, "bearing_alarm.mjs", [("const W = 'wizard';", "const W = 'warlock';")]
    )
    return files


def build(src, uid, out):
    files = {k: (src / uid / k).read_bytes() for k in verify_bundle(src / uid, uid)}
    files.update(extras())
    watch.edition.west_gallery(files)
    install(
        files,
        "dens_inbound.mjs",
        [
            (
                "import assert from",
                "import {lookout} from './lookout_watch.mjs';\nimport assert from",
            ),
            (
                "  const lives = approach",
                """  const check=lookout(h,{wizard:true,canHide:()=>false},world,B);
  let cave=null;
  const lives = approach""",
            ),
            (
                "      if (i > door) outcome = lives.visit(cove - i, clock(), true, dc, !owl);",
                """      check.along(i);
      if(i>door&&!cave){
        const notice=lives.visit(cove-i,clock(),true,dc,!owl);
        if(notice)cave={post:notice,at:clock(),i};
      }""",
            ),
            ("if (i <= door && i >= 51)", "if(i<=74&&i>=51)"),
            (
                "        if (outcome || (!combat",
                """        if(from>68&&i===68&&h.situation.lookout.inside)return;
        if (outcome || (!combat""",
            ),
            ("((owl || heard) && dc <=", "((owl || heard) && (cave?0:dc) <="),
            (
                """            signal = { i, j, radius, heard, watching };
            outcome = 'B6';""",
                """            signal??={i,j,radius,heard,watching};
            check.seen(i,-1,cave?0:dc);""",
            ),
            (
                "    const start = s.session.audit().length,",
                "    assert.ok(arm==='owl');check.prepare(first);\n    const start = s.session.audit().length,",
            ),
            (
                "      if (join && !outcome",
                "      if(check.close(s,i))outcome='alarm';\n      if (join && !outcome",
            ),
            (
                "      reported: recon.read(),",
                "      lookout:check.report(),cave,reported:recon.read(),",
            ),
        ],
    )
    install(
        files,
        "dens_home.mjs",
        [
            (
                "import assert from",
                "import {alarm} from './bearing_alarm.mjs';\nimport assert from",
            ),
            ("backEdges = [17, 30]", "backEdges = [17, 30, 51, 60]"),
            (
                "  function run(s, probe) {",
                """  function run(s, probe, first) {
    if(probe.outcome==='alarm'){
      i=probe.i;
      assert.ok([51,60].includes(i)&&a().con==='Polymorph'&&a().temp===1);
      const start=s.session.audit().length;
      const form={actor:a(),wizard:true,active:()=>a().con==='Polymorph'&&a().temp===1,
        end(){a().con=null;a().temp=0;}};
      const bell=alarm(h,form,world,()=>false,()=>i,()=>probe.lookout.alarm);
      bell.open(first,{i,location:probe.where,outcome:'seen-in-B6'});
      bell.afterSignal(s,B);
      if(able(B)){
        ready=true;
        s.sceneTurn(B,v=>v.attempts.find(x=>x.adapterId===leave.id));
        assert.ok(jump&&at(B)===home);
      }
      const audit=s.session.audit().slice(start);
      assert.deepEqual(s.session.assessment().executionFaults,[]);
      const costs=audit.filter(e=>e.type==='payment').map(e=>[
        e.actionId,e.actorId,e.at,e.accepted,e.before[B].state.slots,e.after[B].state.slots]);
      return {alarm:bell.report(),costs,moves,seen:false,jump,at:clock(),hp:a().hp,
         temp:a().temp,con:a().con||null,where:at(B),after:[...a().slots],rankEligible:false};
    }""",
            ),
        ],
    )
    install(
        files,
        "cove_west_run.mjs",
        [
            (
                "    console.log(JSON.stringify({prior:{seed:world.seed,label,...first},after:null}));continue;",
                "    console.log(JSON.stringify({source:{seed:world.seed,first,probe:null,retreat:null},trip:null,visit:null}));continue;",
            ),
            (
                """  assert.ok(probe.join);
  const retreat=s.league.homeward(s,probe);""",
                """  const retreat=probe.outcome==='declined'?null:s.league.homeward(s,probe,first);""",
            ),
            (
                "  const trip=s.league.reenter",
                """  if(!retreat||probe.outcome==='alarm'){
       console.log(JSON.stringify({source,trip:null,visit:null}));continue;
  }
  const trip=s.league.reenter""",
            ),
        ],
    )
    return seal(out, files)


def schedule():
    meta = json.loads((wing_trials.PUBLIC / "bard.json").read_bytes())[0]
    with (wing_trials.PRIOR / "entry.csv").open(encoding="utf-8-sig") as f:
        contacts = {
            (x["grid"], x["seat"], int(x["seed"]))
            for x in csv.DictReader(f)
            if x["plan"] == "owl" and x["stage"] in ("B2", "B6")
        }
    for (m, _, native, rows), head in zip(
        dens_entry.schedule(), meta["info"][1], strict=True
    ):
        require(m == head[0], "bad ruler")
        group = []
        for role, arm, q in rows:
            if arm != "owl":
                continue
            exposed = (m, role, q["world"]["seed"]) in contacts
            for label, change in watch.CONDITIONS.items():
                if label in ("departure", "pace"):
                    continue
                if not exposed and label != "usual":
                    continue
                req = deepcopy(q)
                req["world"]["situation"].update(
                    response="look",
                    wing=wing_trials.DEFAULT.copy(),
                    lookout={**watch.NORMAL, **change},
                    alarm={"shield": False},
                )
                req["world"]["situation"]["grasp"]["style"] = "usual"
                group.append((role, "owl", label, req))
        yield m, head[-2], native, group


def protocol():
    return {
        "base": digest(watch.protocol()),
        "old": sha((wing_trials.PUBLIC / "summary.json").read_bytes()),
        "file": sha((HERE / "lookout_bard.py").read_bytes()),
    }


def run(src, out, workers):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(src)
        and not (out / "complete.json").exists(),
        "external output required",
    )
    out.mkdir(exist_ok=True, parents=True)
    plan = protocol()
    if not (out / "plan.json").exists():
        write(out / "plan.json", encode(plan))
    require((out / "plan.json").read_bytes() == encode(plan), "changed inputs")
    heads = []
    for m, uid, native, group in schedule():
        clone(src, out, native)
        app = build(src, uid, out)
        pins = []
        for i in range(0, len(group), STRIDE):
            q = [x[-1] for x in group[i : i + STRIDE]]
            file = out / f"{app.name}-{i}.json"
            if not file.exists():
                rs = jobs(app, q, workers)
                write(file, encode([digest(q), digest(rs), rs]))
            a, b, r = json.loads(file.read_bytes())
            require(
                a == digest(q) and b == digest(r) and len(r) == len(q), "broken chunk"
            )
            pins.append([a, b])
            print(m, i + len(q), len(group), flush=True)
        verify_bundle(app, app.name)
        heads.append([m, uid, native, app.name, pins])
    write(out / "complete.json", encode([digest(plan), heads]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("src", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    a = parser.parse_args()
    run(a.src.resolve(), a.out.resolve(), a.workers)
