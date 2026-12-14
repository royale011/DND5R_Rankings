"""Triboar. One trip from the assembly area for a still-visible teammate."""

import argparse
import json
from pathlib import Path

from strength.physical_workers import Job, run_jobs

from . import aftermath_edition as edition
from . import draw_trials as study
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import ROOT, sha
from .validation import digest, encode, verify_bundle

DAY = "2A"


def bind(bundle):
    files = edition.files(bundle)
    install(
        files,
        "adventure/aftermath_aid.mjs",
        [
            (
                "  function call(r, v, budget) {",
                """  const setOut=new Set(),responding=new Map();
  function call(r, v, budget) {""",
            ),
            (
                "if (plan === 'usual' || zone(r) === 'south-safe') return false;",
                """if(plan==='usual')return false;
    const reached=zone(r)==='south-safe';
    if (reached && setOut.has(r.id)) return false;""",
            ),
            (
                "    const reach = word ?",
                """    // An assembly point is not a wall. Never read an off-screen casualty
    // position, future death save or the referee's remaining attacker count.
    if(reached){
      if(!clear)return false;
      const found=choices.find(x=>word||cure||(gear.free(r.id)>=2&&load(r,byId.get(x.id)).weight<=2*load(r,byId.get(x.id)).capacity));
      if(!found)return false;
      setOut.add(r.id);responding.set(r.id,found.id);
      note({action:'visible-return',id:r.id,target:found.id,from:[...r.xy],to:found.point,
        distance:found.distance,seen:v.foes.length,hands:gear.free(r.id),hasSpell:word||cure});
    }
    if(responding.has(r.id)&&(!clear||!choices.some(x=>x.id===responding.get(r.id))))responding.delete(r.id);
    const coming=responding.get(r.id);
    const reach = word ?""",
            ),
            (
                "const victim = choices.find(",
                "const victim = (coming ? choices.filter(x=>x.id===coming) : choices).find(",
            ),
            ("if (withdrawal(r, v) &&", "if (!coming && withdrawal(r, v) &&"),
            (
                "if (ordinary.bonus?.name === 'Healing Word'",
                "if (!coming && ordinary.bonus?.name === 'Healing Word'",
            ),
        ],
    )
    return edition.seal(bundle.parent, files)


def observer():
    data = study.scripts()["run.mjs"]
    old = b"'cover-assessed',"
    require(data.count(old) == 1, "changed log")
    return data.replace(old, b"'visible-return', 'cover-assessed',")


def header():
    return {
        "rankEligible": False,
        "trials": study.contract(DAY, False),
        "observer": sha(observer()),
    }


def run(work, workers):
    require(not work.is_relative_to(ROOT), "external run required")
    path = work / "return"
    path.mkdir(exist_ok=True)
    study.keep(path / "plan.json", encode(header()))
    study.keep(path / "return.mjs", observer())
    folder = work / "bases" / "giants"
    parents = json.loads((work / DAY / "programs.json").read_bytes())
    refs = {tuple(k): bind(folder / n) for *k, n in parents}
    study.keep(path / "versions.json", encode([[*k, v.name] for k, v in refs.items()]))
    jobs = list(study.inputs(DAY))
    seals = []
    for i in range(0, len(jobs), 28):
        todos = []
        blocks = []
        for q in jobs[i : i + 28]:
            spec = {**q, "arm": "return"}
            sub = refs[study.address(q)]
            token = digest(spec)
            dest = path / (token + ".json.gz")
            part = path / (token + ".part")
            blocks.append((q, sub, dest, part))
            if dest.exists() or part.exists():
                continue
            todos.append(
                Job(
                    token,
                    [
                        "node",
                        "--v8-pool-size=1",
                        str(path / "return.mjs"),
                        str(sub),
                        DAY,
                        json.dumps([{**spec, "where": str(part)}]),
                    ],
                    env={
                        "DRAW_RULE": "separate",
                        "DRAW_CHECK": "clean",
                        "UV_THREADPOOL_SIZE": "1",
                    },
                    timeout=200,
                )
            )
        if todos:
            for r in run_jobs(todos, workers):
                require(
                    r.exitcode == 0 and not r.timed_out and not r.error,
                    r.key + " " + r.stderr.decode(errors="replace")[-760:],
                )
        for q, sub, dest, part in blocks:
            item = study.old.load(dest if dest.exists() else part)
            seals.append(study.read(q, "return", item, sub.name))
            if not dest.exists():
                part.replace(dest)
        print(len(seals), flush=True)
    for v in refs.values():
        verify_bundle(v, v.name)
    study.keep(
        path / "complete.json", encode({"header": digest(header()), "seals": seals})
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("--workers", type=int, default=1)
    opts = p.parse_args()
    run(opts.work.resolve(), opts.workers)
