"""4A. A prearranged signal is a message, not free spell recognition."""

import argparse
import json
from pathlib import Path

from strength.physical_workers import Job, run_jobs

from . import aftermath_edition as versions
from . import rescue_trials as ice
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle

LANES = ("gesture", "silent")


def learn(body):
    # In this fixed-order room only, the first directly observed ordinary
    # turns establish the relative order. No off-turn action, roll or
    # missing actor fills in a gap. Rotate only after every relevant cue.
    install(
        body,
        "adventure/icecrown_npcs.mjs",
        [
            (
                "const log=(kind,data={})=>journal.push({at:party.clock(),owner,round,kind,...data});",
                """
  const seenTurns=[];
  const log=(kind,data={})=>{
    journal.push({at:party.clock(),owner,round,kind,...data});
    if(round!==1 || data.id!==owner || seenTurns.includes(owner))return;
    if(!((kind==='main'&&owner==='Cleric')||(kind==='chain'&&L.includes(owner))||
       (kind==='own-turn'&&owner==='Wizard')))return;
    if(!able('Wizard') || (owner!=='Wizard'&&!visible('Wizard',owner,60)))return;
    seenTurns.push(owner);
    journal.push({at:party.clock(),owner,round,kind:'turn-cue',from:owner,
      feet:owner==='Wizard'?0:space.distance('Wizard',owner)});
  };""",
            ),
            (
                "continuation?.install({arrangement:",
                "continuation?.install({observedOrder:()=>seenTurns.slice(),arrangement:",
            ),
            (
                "    const view=entered=>",
                "    if(round===1&&id==='Wizard')log('own-turn',{id});\n    const view=entered=>",
            ),
        ],
    )
    install(
        body,
        "adventure/rescue_engine.mjs",
        [
            ("const ring = initiative(),", "const ring = api.observedOrder(),"),
            (": !options.publicOrder", ": ![w,c,...foes].every(t=>ring.includes(t))"),
        ],
    )


def script(learned):
    body = ice.scripts()
    if learned:
        install(
            body,
            "aftermath_crown_probe.mjs",
            [("'pledge-seen',", "'pledge-seen','own-turn','turn-cue',")],
        )
    return body


def edition(folder, lane, learned=False):
    require(lane in LANES, "not an information condition")
    body = versions.files(folder)
    # The speaker already spent the action on an agreed spell. This is
    # its own-turn declaration. Only a witness can record the brief signal.
    install(
        body,
        "adventure/icecrown_npcs.mjs",
        [
            (
                "extra?.observed(id,spell);if(stopped(id))",
                """if(id==='Cleric' && spell==='Mass Heal' && owner===id && able(id) && SIGNAL)
         extra?.observed(id,'pledge-start');
       if(stopped(id))""".replace("SIGNAL", "true" if lane == "gesture" else "false"),
            )
        ],
    )
    install(
        body,
        "adventure/rescue_engine.mjs",
        [
            ("function message(id, spell) {", "function message(id, cue) {"),
            (
                "if (id === c && spell === 'Mass Heal' && promise && observed(c))",
                "if (id === c && cue === 'pledge-start' && promise && observed(c))",
            ),
        ],
    )
    install(
        body,
        "adventure/icecrown_policy.mjs",
        [
            (
                "function interruptChoice(view){return view.enabled",
                """function interruptChoice(view){
  if(Object.keys(view).sort().join(',')!=='able,enabled,reaction,seesHostileCast')throw Error('private reaction input');
  return view.enabled""",
            )
        ],
    )
    if learned:
        learn(body)
    return versions.seal(folder.parent, body)


def requests(n):
    return [
        q
        for q in ice.schedule("guard")
        if q["policy"] in ("regular", "private")
        and any(start <= q["seed"] < start + n for _, start in ice.PANELS)
    ]


def run(root, workers, n, learned=False):
    require(
        not root.exists() and not root.is_relative_to(ROOT) and 1 <= n <= ice.SIZE,
        "new outside workspace",
    )
    root.mkdir(parents=True)
    source = ice.build.build(root / "base")
    program = versions.seal(root, script(learned)) / "run.mjs"
    trials = [q for q in requests(n) if not learned or q["policy"] == "private"]
    header = []
    for lane in LANES:
        jobs = []
        order = []
        forks = {key: edition(v, lane, learned) for key, v in source.items()}
        for (mode, control), folder in sorted(forks.items()):
            rows = [q for q in trials if ice.address(q) == (mode, control)]
            # A substitute never made the pledge. Its unchanged runs
            # remain in both denominators. A cold replay checks both arms.
            for i in range(0, len(rows), 4):
                data = []
                for q in rows[i : i + 4]:
                    path = root / (lane + "-" + digest(q) + ".json.gz")
                    data.append(dict(q, where=str(path)))
                    order.append((q, folder, path))
                jobs.append(
                    Job(
                        digest(data),
                        [
                            "node",
                            "--v8-pool-size=1",
                            str(program),
                            str(folder),
                            "4A",
                            json.dumps(data),
                        ],
                        env={
                            "DRAW_CHECK": "clean",
                            "DRAW_RULE": "separate",
                            "UV_THREADPOOL_SIZE": "1",
                        },
                        timeout=240,
                    )
                )
        for r in run_jobs(jobs, workers):
            require(
                not r.error
                and not r.exitcode
                and not r.stdout_truncated
                and not r.timed_out,
                r.stderr.decode(errors="replace")[-1200:],
            )
        for folder in forks.values():
            verify_bundle(folder, folder.name)
        for q, folder, path in order:
            row = ice.build.earlier.draws.old.load(path)
            ice.build.earlier.crown.validate(q, row, folder.name)
            header.append([lane, q, digest(row)])
        print(lane, len(order), flush=True)
    write(
        root / "pack.json",
        encode({"program": program.parent.name, "rankEligible": False, "rows": header}),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--n", type=int, default=ice.SIZE)
    p.add_argument("--learned", action="store_true")
    a = p.parse_args()
    run(a.out.resolve(), a.workers, a.n, a.learned)
