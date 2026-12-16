"""Check the actual path of a second living scout up to the first observation."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import dens_repair as repair
from . import grasp_field as starts
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

NEW = ("dens_inbound.mjs", "dens_board.mjs", "dens_board.json")
EDITS = ("cove_west_run.mjs", "storm.mjs", "contest_day.mjs", "backup_scout.mjs")
ARMS = ("owl", "surprise", "lookout", "invisible")
ORIGIN = starts.base.PUBLIC


def build(src, out, uid, native):
    clone(src, out, native)
    files = {k: (src / uid / k).read_bytes() for k in verify_bundle(src / uid, uid)}
    files.update({n: (HERE / n).read_bytes() for n in NEW})
    k = "cove_west_run.mjs"
    r = files[k].decode()
    files[k] = (
        r[: r.index("  const next=afterFirst(s,result,world,policy);")]
        + """  const probe=first.stop==='returned'?s.league.probe(s,first):null;
  console.log(JSON.stringify({seed:world.seed,first,probe}));
}
"""
    ).encode()
    install(
        files,
        "storm.mjs",
        [
            (
                "import {vaults}",
                "import {places as ground,edges as trailEdges} from './dens_board.mjs';\nimport {vaults}",
            ),
            (
                "  extension?.map(coords,paths);",
                "  extension?.map(coords,paths);Object.assign(coords,ground);",
            ),
            ("edges:[...links,lane", "edges:[...trailEdges,...links,lane"),
            (
                "  const speed=id=>{",
                """  const speed=id=>{
      if(id==='warlock'&&able(id)&&member(id).actor.con==='Polymorph'&&member(id).actor.temp===1)return 60;""",
            ),
        ],
    )
    install(
        files,
        "contest_day.mjs",
        [
            (
                "import {alternative}",
                "import {explore} from './dens_inbound.mjs';\nimport {alternative}",
            ),
            (
                "  const recon=alternative(h);",
                "  const recon=alternative(h);const inside=explore(h,world,recon);",
            ),
            (
                "report,rally,relief,detour:",
                "probe:inside.run,report,rally,relief,detour:",
            ),
            (
                "adapters: [...vigil.adapters",
                "adapters: [...inside.adapters,...vigil.adapters",
            ),
        ],
    )
    install(
        files,
        "backup_scout.mjs",
        [
            (
                "[bard,guide].every(id=>at(id)==='cove'&&able(id))",
                "able(guide)&&able(bard)&&at(guide)==='cove'&&at(bard)===(told?'trail-65':'cove')",
            ),
        ],
    )
    return seal(out, files)


def schedule():
    heads = json.loads((ORIGIN / "inputs.json").read_bytes())["heads"]["field"]
    for (m, ref, _, native, cases), (g, side, _, uid, _) in zip(
        starts.schedule(), heads, strict=True
    ):
        require(m == g and ref == side, "different seats")
        jobs = []
        for _, role, _, plan, original in cases:
            if plan != "step" or role not in ("Ref", "Wizard"):
                continue
            for name in ARMS:
                q = deepcopy(original)
                sit = q["world"]["situation"]
                sit.pop("packet")
                sit["probe"] = name
                jobs.append((role, name, q))
        yield m, uid, native, jobs


def protocol():
    return {n: sha((HERE / n).read_bytes()) for n in (*NEW, "dens_entry.py")}


def run(src, out, workers):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(src)
        and not (out / "complete.json").exists(),
        "external work",
    )
    out.mkdir(exist_ok=True, parents=True)
    spec = protocol()
    if not (out / "plan.json").exists():
        write(out / "plan.json", encode(spec))
    require((out / "plan.json").read_bytes() == encode(spec), "different plan")
    heads = []
    for m, uid, native, cases in schedule():
        program = build(src, out, uid, native)
        pins = []
        for i in range(0, len(cases), 32):
            jobs = [q for _, _, q in cases[i : i + 32]]
            dest = out / f"{program.name}-{i}.json"
            if not dest.exists():
                rows = repair.edge.io.jobs(program, jobs, workers)
                write(dest, encode([digest(jobs), digest(rows), rows]))
            a, b, rows = json.loads(dest.read_bytes())
            require(
                len(jobs) == len(rows) and digest(jobs) == a and digest(rows) == b,
                "incomplete program",
            )
            pins.append([a, b])
            print(m, i + len(rows), len(cases), flush=True)
        verify_bundle(program, program.name)
        heads.append([m, uid, program.name, pins])
    write(out / "complete.json", encode([digest(spec), heads]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.source.resolve(), a.out.resolve(), a.workers)
