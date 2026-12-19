"""Alternate release on a real ally signal. No free holding, reaction, or refund."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import shuttle_trials as trials
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

PLANS = ("signal", "hostile", "silence")


def bind(files):
    files["shuttle_cue.mjs"] = (HERE / "shuttle_cue.mjs").read_bytes()
    install(
        files,
        "split_return.mjs",
        [
            (
                "import {retainedConsent}",
                "import {prepare} from './shuttle_cue.mjs';\nimport {retainedConsent}",
            ),
            (
                "    if(access.shuttle.waiting())return true;",
                "    if(cue.active()||access.shuttle.waiting())return true;",
            ),
            (
                "      assert.ok(ctx.paid);",
                "      assert.ok(ctx.paid||ctx.opportunity&&cue.active()&&ctx.actorId==='wizard');",
            ),
            (
                "  const act = (o, ch",
                "  const cue=prepare(h,{access,prices,b,jump,source,mission:()=>mission});\n  const act = (o, ch",
            ),
            (
                "  function start(s, u) {",
                """  function start(s, u) {
    if(u.id==='wizard'&&cue.active()){cue.expire();return false;}""",
            ),
            (
                "      mission.again=clock(); mission.state='outbound';\n      return true;",
                "      mission.again=clock(); mission.state='outbound';\n      cue.start(s);return false;",
            ),
            (
                "    adapters: [jump, word,",
                "    cue,adapters: [...cue.adapters,jump, word,",
            ),
        ],
    )
    install(
        files,
        "contest_day.mjs",
        [
            (
                "  rally.gate(shuttle.canSend);",
                "  rally.gate(()=>shuttle.canSend()&&!relief.cue.active());",
            ),
            (
                "{step,shore,shuttle,",
                "{step,shore,shuttle,window:()=>world(()=>battle.guardWindow()),",
            ),
            (
                "if(u.behind){if(shuttle.scheduled())shuttle.process(s,u.id);continue;}",
                "if(u.behind){if(shuttle.scheduled()){shuttle.process(s,u.id);relief.cue.signal(s);}continue;}",
            ),
        ],
    )
    install(
        files,
        "shuttle_dock.mjs",
        [
            (
                "if (pending && items(W).length) return false;",
                "if (pending) return false;",
            ),
            ("    canSend,", "    canSend,absent:()=>moving(G),"),
        ],
    )
    install(
        files,
        "contest_rounds.mjs",
        [
            (
                "    geometry,\n    record,",
                "    geometry,marker:()=>{owner='cleric';},guardWindow:()=>legendary(),\n    record,",
            )
        ],
    )
    # The base turn authority handles only actions on the acting PC's turn.
    # This exact reaction requires a separate unused opportunity at Session.start.
    install(
        files,
        "turn_authority.mjs",
        [
            (
                "      if (plan.rest) return !r.active;",
                """      if (plan.rest) return !r.active;
      if (id==='wizard'&&plan.channel==='reaction'&&plan.release==='shuttle:held-door')
        return r.m.actor.react&&r.m.actor.con===plan.release;""",
            )
        ],
    )
    install(
        files,
        "contest_observer.mjs",
        [
            (
                "    shuttle:{",
                """    cue:game.league.relief.cue.record(),
    opportunities:end.filter(e=>e.adapterId==='shuttle-ready'||e.adapterId==='shuttle-release')
      .map(e=>[e.at,e.actorId,e.actionId,e.channel,e.adapterId,e.opportunity?.id??null,
        e.before.wizard.state.slots,e.after.wizard.state.slots,e.changes]),
    shuttle:{""",
            )
        ],
    )


def groups(work, pilot=False):
    stamp, versions = json.loads((work / "complete.json").read_bytes())
    require(stamp == digest(trials.plan()), "unknown earlier study")
    for (m, _, native, jobs), (mode, uid, pins) in zip(
        trials.groups(), versions, strict=True
    ):
        require(m == mode, "different grid")
        verify_bundle(work / uid, uid)
        old = []
        for i, (tag, k, mark) in enumerate(pins[:8]):
            x, y, v = json.loads((work / f"{uid}-{tag}.json").read_bytes())
            require(
                tag == str(64 * i)
                and k
                == x
                == digest(
                    [trials.request(q, "hold") for q in jobs[64 * i : 64 * i + 64]]
                )
                and mark == y == digest(v),
                "changed cases",
            )
            old.extend(v)
        secure = trials.selection(old, jobs)[2]
        rows = []
        for name in PLANS:
            for q in secure:
                if pilot and q["world"]["seed"] not in (
                    12104025,
                    89251132,
                    12104216,
                    12104021,
                ):
                    continue
                j = deepcopy(q)
                j["world"]["situation"]["cue"] = name
                rows.append(j)
        yield m, uid, native, rows


def label(pilot):
    return {
        "rankEligible": False,
        "pilot": pilot,
        "parent": trials.plan(),
        "files": {
            x: sha((HERE / x).read_bytes())
            for x in ("shuttle_cue.mjs", "shuttle_reaction.py")
        },
    }


def run(work, path, workers, pilot=False):
    require(
        not path.is_relative_to(work)
        and not path.is_relative_to(ROOT)
        and not (path / "complete.json").exists(),
        "external area needed",
    )
    path.mkdir(exist_ok=True, parents=True)
    plan = label(pilot)
    if not (path / "plan.json").exists():
        write(path / "plan.json", encode(plan))
    require(json.loads((path / "plan.json").read_bytes()) == plan, "changed costs")
    proofs = []
    for mode, uid, native, rows in groups(work, pilot):
        clone(work, path, native)
        files = (
            trials.child.source.earlier.branch.trials.first.parent.reach_edition.load(
                work / uid
            )
        )
        bind(files)
        child = seal(path, files)
        pins = []
        for i in range(0, len(rows), 32):
            part = path / f"{child.name}-{i}.json"
            batch = rows[i : i + 32]
            if not part.exists():
                v = trials.driver.jobs(
                    [*trials.driver.NODE, str(child / "contest_observer.mjs")],
                    batch,
                    workers,
                    1,
                )
                write(part, encode([digest(batch), digest(v), v]))
            q, r, items = json.loads(part.read_bytes())
            require(
                q == digest(batch) and r == digest(items) and len(items) == len(batch),
                "changed outcomes",
            )
            pins.append(r)
            print(mode, i + len(items), flush=True)
        proofs.append([mode, child.name, pins])
    write(path / "complete.json", encode([digest(plan), proofs]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("base", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--pilot", action="store_true")
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.base.resolve(), a.out.resolve(), a.workers, a.pilot)
