"""Keep both objects in the same session. Never transplant an earlier hoard."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import treasury_eyes_report as report
from . import treasury_survey as parent
from . import treasury_transport as io
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

CODE = "treasury_return.mjs"
CHANGES = (
    "treasury_finish.mjs",
    "cove_west_run.mjs",
    "reach_scene.mjs",
    "storm.mjs",
    "horizon_map.mjs",
)
ARMS = {
    "old": ("total", False, "hand", False),
    "inner": ("total", True, "hand", False),
    "pace": ("total", True, "walk", False),
    "hand": ("three-quarters", True, "hand", False),
    "walk": ("three-quarters", True, "walk", False),
    "entry": ("three-quarters", True, "walk", True),
    "lip": ("three-quarters", True, "walk", False),
    "back": ("three-quarters", True, "walk", False),
    "hand-lip": ("three-quarters", True, "hand", False),
    "hand-back": ("three-quarters", True, "hand", False),
}


def build(src, out, uid):
    files = {k: (src / uid / k).read_bytes() for k in verify_bundle(src / uid, uid)}
    files[CODE] = (HERE / CODE).read_bytes()
    # Only the Guide walks between the two landing squares and the hoard.
    # The Bard, the teleport offset and the hand's range retain their origin.
    install(
        files,
        "horizon_map.mjs",
        [
            (
                "const treasure = [north.at(-1),['B13-cover',31,20],['B13-hoard',30,22]];",
                "const treasure = [['B13-entry',33,18],['B13-turn',33,20],['B13-cover',31,20],['B13-hoard',30,22]];",
            ),
            (
                "for(const node of seq)zones[node[0]]=point(node);",
                "for(const node of seq)zones[node[0]]=node[0]==='B13-entry'?point(eye.at(-1)):point(node);",
            ),
        ],
    )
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
                "import {afterFirst}",
                "import {noise,finish} from './treasury_return.mjs';\nimport {afterFirst}",
            ),
            (
                "  const s = openStormCove(world);",
                "  world.situation.noise=noise(world.seed);world.situation.quiet=5*noise(world.seed,'hoard');\n  const s = openStormCove(world);",
            ),
            (
                "  console.log(JSON.stringify({seed:world.seed,label,...structuredClone(result),next:afterFirst(s,result,world,policy)}));",
                """  const first=structuredClone(result);
  const next=afterFirst(s,result,world,policy);
  console.log(JSON.stringify({seed:world.seed,label,...first,next,last:finish(s,{...next,deadline:first.night},policy)}));""",
            ),
        ],
    )
    install(
        files,
        "reach_scene.mjs",
        [
            (
                "const cells = line(coords[loot], coords[spot]),",
                """const cells = [...line(coords[loot],coords['B13-cover']),...line(coords['B13-cover'],coords['B13-turn']).slice(1),
            ...line(coords['B13-turn'],[165,90,0]).slice(1)],""",
            ),
            (
                "hand.control = { at: clock(), id: ctx.actionId, feet: r.payload.feet };",
                "hand.control = { at: clock(), id: ctx.actionId, feet: r.payload.feet, cells:r.payload.cells };",
            ),
            ("payload: { feet: cost.feet }", "payload: { feet: cost.feet,cells }"),
            (
                "import { line }",
                "import {sample} from './treasury_return.mjs';\nimport { line }",
            ),
            (
                "  const identified = (id) =>",
                "  const specimen=sample(h,briefings);\n  const identified = (id) =>",
            ),
            (
                "&& holder('B6-gem') === scout;",
                "&& (holder('B6-gem') === scout || specimen.by(id));",
            ),
            ("adapters: [assess,", "adapters: [specimen.action,assess,"),
            (
                "return structuredClone({ discovery, hand, alert, closed, lb: mass(gem) });",
                "return structuredClone({ specimen:specimen.read(),discovery, hand, alert, closed, lb: mass(gem) });",
            ),
        ],
    )
    install(
        files,
        "storm.mjs",
        [
            (
                "  const fare=(from,to,t)=>westCost",
                "  const strides=[];\n  const fare=(from,to,t)=>westCost",
            ),
            (
                "function detection(id,zone,sample=coords[zone]){",
                """function detection(id,zone,sample=coords[zone]){
    if(id==='rogue'&&zone==='B13-entry')sample=[165,90,0];""",
            ),
            (
                "    lease.diagonal=payload.price.carry;",
                """    if(ctx.actorId==='rogue'&&payload.to.includes('B13-'))
      strides.push([clock(),ctx.actionId,payload.to,payload.ft,payload.price.carry]);
    lease.diagonal=payload.price.carry;""",
            ),
            (
                "contacts:()=>plain(contactLog)",
                "strides:()=>plain(strides),contacts:()=>plain(contactLog)",
            ),
            (
                "import {lookouts} from './horizon_map.mjs';",
                "import {lookouts as initialLookouts} from './horizon_map.mjs';",
            ),
            (
                "  const b6Guards=",
                "  const lookouts={...initialLookouts,dragon:situation.ledge};\n  const b6Guards=",
            ),
            (
                "      const auditory=acoustics===",
                """      const veil=zone.startsWith('B13-')&&id==='rogue'&&west.report().veil;
      const unseen=veil&&clock()<veil.until&&member('warlock').actor.con==='Invisibility';
      const auditory=zone.startsWith('B13-')&&id==='rogue'&&!zone.endsWith('entry')?
        (d<=situation.quiet?'available':'unavailable'):acoustics===""",
            ),
            (
                "(exposed||checkDC===null)&&cover!=='total'",
                "(exposed||checkDC===null)&&!unseen&&cover!=='total'",
            ),
            (
                "const cover=exposed?'none':zone.startsWith('B6-')||zone==='B13-entry'?'total':b13Cover;",
                "const cover=exposed?'none':zone.startsWith('B6-')||(zone==='B13-entry'&&!situation.entryOpen)?'total':b13Cover;",
            ),
        ],
    )
    return seal(out, files)


def case(q, k):
    j = deepcopy(q)
    cover, compare, how, expose = ARMS[k]
    j["world"]["b13Cover"] = cover
    j["world"]["situation"]["entryOpen"] = expose
    j["world"]["situation"]["ledge"] = (
        [105, 50, 40]
        if k.endswith("lip")
        else [80, 55, 40] if k.endswith("back") else [100, 50, 40]
    )
    j["policy"].update(inspect=compare, retrieval=how)
    return j


def schedule():
    src = report.PUBLIC
    meta = json.loads((src / "inputs.json").read_bytes())
    earlier = report.store.restore(src)
    for (m, ref, _, _, batch), (g, side, uid, _) in zip(
        parent.batches(False), meta["headers"], strict=True
    ):
        require(m == g and ref == side, "invalid role")
        if ref:
            continue
        pending = []
        for q, r in zip(batch, earlier["eye", m, ref], strict=True):
            if report.option(q, ref) == "far" and r["next"]["stage"] == "arrived":
                pending.extend((k, case(q, k), r) for k in ARMS)
        yield m, uid, pending


def plan(groups):
    return {
        "rankEligible": False,
        "parent": sha((report.PUBLIC / "summary.json").read_bytes()),
        "code": {k: sha((HERE / k).read_bytes()) for k in (CODE, "treasury_carry.py")},
        "arms": [
            [m, uid, digest([[k, q] for k, q, _ in jobs])] for m, uid, jobs in groups
        ],
    }


def run(src, out, workers, probe):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(src)
        and not (out / "complete.json").exists(),
        "need a new destination",
    )
    out.mkdir(exist_ok=True, parents=True)
    groups = list(schedule())
    for native in {j[3] for j in parent.batches(False) if not j[1]}:
        clone(src, out, native)
    protocol = plan(groups)
    if probe:
        protocol["probe"] = True
    plan_file = out / "plan.json"
    if not plan_file.exists():
        write(plan_file, encode(protocol))
    require(plan_file.read_bytes() == encode(protocol), "wrong schedule")
    headers = []
    for m, uid, jobs in groups:
        engine = build(src, out, uid)
        batch = [q for _, q, _ in jobs]
        if probe:
            batch = batch[: len(ARMS)]
        pins = []
        for i in range(0, len(batch), 64):
            b = batch[i : i + 64]
            path = out / f"{engine.name}-{i}.json"
            if not path.exists():
                rows = io.jobs(engine, b, workers)
                write(path, encode([digest(b), digest(rows), rows]))
            x, y, rows = json.loads(path.read_bytes())
            pair = [digest(b), digest(rows)]
            require([x, y] == pair and len(b) == len(rows), "stale or truncated cargo")
            pins.append(pair)
            print(m, i + len(rows), flush=True)
        verify_bundle(engine, engine.name)
        headers.append([m, engine.name, pins])
    write(out / "complete.json", encode([digest(protocol), headers]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--probe", action="store_true")
    a = p.parse_args()
    run(a.source.resolve(), a.out.resolve(), a.workers, a.probe)
