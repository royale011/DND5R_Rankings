"""Second-pass probes for the three group-initiative experiments."""

import json
import sys
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import formation_continue
from . import formation_trials as trials
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

HERE = Path(__file__).parent


def corrected(root, base):
    files = opened(base)
    f = "adventure/steading_turns.mjs"
    change(
        files,
        f,
        [
            (
                "if(c.some(b=>b.team!==r.team&&!visible(r,b))){missing('Actual contact",
                """if(c.some(b=>b.actor.dead&&b.team!==r.team&&!visible(r,b))){
     note({action:'encountered terrain',id:r.id,atPoint:[...r.xy],next:q,feet,spent,cost,dead:c.filter(b=>b.actor.dead).map(b=>b.id),live:c.filter(b=>!b.actor.dead).map(b=>b.id)});
    }
    if(c.some(b=>!b.actor.dead&&b.team!==r.team&&!visible(r,b))){missing('Actual contact""",
            )
        ],
    )
    return seal(root / "units", files)


def extra(site):
    for q in trials.inputs(site):
        if site == "3A":
            if q["seed"] == 27122304:
                yield q | {"window": "body", "arm": "single"}
            for variant in ["default", "split"]:
                yield q | {
                    "window": variant,
                    "arm": "post",
                    "scenario": q["scenario"]
                    | {"localWatch": False, "variant": variant},
                }
        elif site == "3E" and q["window"] == "immediate":
            for label, opts in [
                ("attack", {}),
                ("divided", {"deliver": False, "rear": True}),
            ]:
                yield q | {
                    "window": label,
                    "arms": ["single", "post", "clock"],
                    "scenario": {"variant": "assault"},
                    "choice": opts,
                }


def driver(site):
    if site == "3E":
        return trials.CODE.read_text()
    body = formation_continue.CODE.read_text()
    # Retain the exact earlier policy, not a fresh choice from behind the screen.
    spot = "   forces:r.state.forces,positions:r.state.pcs"
    require(body.count(spot) == 1, "changed movement evidence")
    return body.replace(
        spot,
        """   bodies:r.state.npcs.filter(x=>x.force).map(x=>[x.id,x.hp,x.dead,x.leftGateAt,x.passedLast]),
   contacts:t.referee.registry.history.filter(e=>e.action==='encountered terrain'),
   casualties:t.referee.registry.history.filter(e=>e.action==='damage'&&e.after.dead&&!e.before.dead).map(e=>[e.at,e.id,e.cause]),
   forces:r.state.forces,positions:r.state.pcs""",
    )


def prepare(root, site):
    versions = trials.editions(root, site)
    if site == "3A":
        versions[1] = str(corrected(root, Path(versions[1])))
    return versions


def run(root, site, n):
    require(
        not root.resolve().is_relative_to(ROOT.resolve())
        and site in ("3A", "3E")
        and 1 <= n <= 12,
        "external only",
    )
    folder = root / "secondary" / site
    folder.mkdir(parents=True, exist_ok=True)
    code = folder / "check.mjs"
    if not code.exists():
        code.write_text(driver(site))
    require(code.read_text() == driver(site), "different replay observer")
    programs = prepare(root, site)
    jobs = []
    pending = {}
    for q in extra(site):
        job = digest(q)
        path = folder / (job + ".json")
        if path.exists():
            require(json.loads(path.read_bytes())["q"] == q, "different condition")
            continue
        args = (
            [site, programs[1], json.dumps(q)]
            if site == "3A"
            else [site, *programs, json.dumps([q])]
        )
        pending[job] = (q, path)
        jobs.append(
            Job(
                job,
                ["node", "--v8-pool-size=1", str(code), *args],
                timeout=900,
                env={"UV_THREADPOOL_SIZE": "1"},
            )
        )
    errors = []
    for i in range(0, len(jobs), n):
        for t in run_jobs(jobs[i : i + n], n):
            q, dest = pending[t.key]
            if t.timed_out or t.error or t.exitcode or t.stdout_truncated:
                errors.append([q, t.stderr.decode(errors="replace")[:1024]])
                continue
            value = json.loads(t.stdout)
            require(value["q"] == q and not value["rankEligible"], "foreign input")
            with dest.open("xb") as f:
                f.write(
                    encode(
                        value
                        | {
                            "codes": [Path(v).name for v in programs],
                            "runner": digest(code.read_text()),
                        }
                    )
                )
        print(i, site, len(errors), flush=True)
    require(not errors, str(errors[:1]))


if __name__ == "__main__":
    run(Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]))
