"""Use the physical door threshold. Compare leaving after a heal with watching the bend."""

import json
import sys
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import exit_checks
from . import formation_trials as trial
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

HERE = Path(__file__).parent
CODE = HERE / "formation_bend.mjs"


def amend(base, root, legacy=False):
    files = opened(base)
    p = "adventure/mountain_turns.mjs"
    files["adventure/initial_policy.mjs"] = files["adventure/" + exit_checks.LABEL]
    files["adventure/" + exit_checks.LABEL] = (
        exit_checks.HERE / "clear_exit.mjs"
    ).read_bytes()
    change(
        files,
        p,
        [
            ("pc[j]===100", "pc[j]>=92.5&&pc[j]<=100&&!day.party[j].dead", 3),
            (
                "  function pcTurn(_,i){",
                """  const observedBend=new Set();
  function pcTurn(_,i){""",
            ),
            (
                "    if(able(a))movePC(i,choice.goal,budget);",
                """    let next=choice.goal;
    const plan=process.env.MOUNTAIN_WAIT;
    if(['look','again'].includes(plan)&&v.phase==='retreat'&&v.order.goal==='withdraw'&&
       v.point>20&&v.point<=25+budget&&next<=20&&choice.bonus?.name==='Healing Word'&&
       !v.rescue.passenger&&!v.rescue.carriedBy&&v.spells.includes('Healing Word')&&a.slots.some(n=>n>0)&&able(a)&&
       (!observedBend.has(i)||plan==='again')){
      const target=v.allies.find(y=>y.id===choice.bonus.target);
      // The outside corner at 20 is opaque. Only use a visible injured
      // companion, the walked approach, and the caster's remaining spell.
      if(target?.visible&&target.down&&target.point>25&&target.point<85&&
          distance(point(25,lane[i]),target.physicalPoint)<=60&&
          frame.events.some(e=>e.detail?.action==='hp-restored'&&e.detail.actorId===target.id)){
        observedBend.add(i);
        record({action:'bend',at:frame.now,id:v.id,patient:target.id,from:v.point,
          target:target.physicalPoint,budget,until:25,visible:true,remaining:a.slots.slice(),foes:v.foes.map(e=>e.id)});
        next=25;
      }
    }
    if(able(a))movePC(i,next,budget);""",
            ),
        ],
    )
    if legacy:
        files["adventure/" + exit_checks.LABEL] = files.pop(
            "adventure/initial_policy.mjs"
        )
        change(
            files,
            p,
            [("pc[j]>=92.5&&pc[j]<=100&&!day.party[j].dead", "pc[j]===100", 3)],
        )
    return seal(root / "units", files)


def generate(root, legacy=False):
    versions = trial.editions(root, "1E")
    return amend(Path(versions[1]), root, legacy)


def subjects(engine):
    if engine == "extra":
        for base in trial.inputs("1E"):
            for i in (1000, 2000, 3000, 4000):
                yield base | {"seed": base["seed"] + i}
    else:
        yield from trial.inputs("1E")


def run(root, n, scope):
    require(
        not root.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16,
        "external only",
    )
    require(scope in ("bend", "extra", "hall"), "unknown condition")
    version = generate(root, scope == "hall")
    folder = root / ("checked-" + scope)
    folder.mkdir(exist_ok=True)
    jobs = []
    for q in subjects(scope):
        job = digest(q)
        jobs.append(
            Job(
                job,
                ["node", "--v8-pool-size=1", str(CODE), str(version), json.dumps(q)],
                timeout=240,
                env={"UV_THREADPOOL_SIZE": "1"},
            )
        )
    for v in run_jobs(jobs, n):
        require(
            not v.timed_out
            and not v.error
            and not v.exitcode
            and not v.stdout_truncated,
            v.stderr.decode(errors="replace")[:1345],
        )
        row = json.loads(v.stdout)
        require(digest(row["q"]) == v.key, "wrong start")
        dest = folder / (v.key + ".json")
        content = encode(
            row | {"program": version.name, "runner": digest(CODE.read_text())}
        )
        if dest.exists():
            require(dest.read_bytes() == content, "changed battle")
        else:
            dest.write_bytes(content)
    print("checked", len(jobs))


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3])
