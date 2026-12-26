"""Marching enemies keep their mission on losing sight. Applies before any contact."""

import json
import sys
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import formation_contact as dark
from . import formation_map as maps
from . import formation_secondary as second
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode


def assignments():
    for q in second.extra("3A"):
        if q["window"] != "body":
            yield q
    yield from maps.plans()


def revise(root, source):
    files = opened(dark.alter(root, source))
    name = "adventure/steading_turns.mjs"
    text = files[name].decode()
    key = "  if(!seen.length&&r.area==='outside')for(const [id,k] of r.lastKnown)"
    start = text.index(key)
    stop = text.index("  if(!r.force){if(r.attackedAt", start)
    change(
        files,
        name,
        [
            (
                text[start:stop],
                """  // An old report isn't a current observable target. Troops without
  // an active contact continue to the interception line on their own road.
  if(!seen.length&&r.area==='outside'&&r.force&&r.lastKnown.size){
    note({action:'lost-active-contact',id:r.id,point:r.xy,reports:[...r.lastKnown.values()]});
    r.lastKnown.clear();
  }
""",
            )
        ],
    )
    return seal(root / "units", files)


def script():
    return dark.script().replace(
        "   bumps:",
        """   lost:t.referee.registry.history.filter(e=>e.action==='lost-active-contact').map(e=>[e.at,e.id,e.point,e.reports.at(-1).at]),
   callers:t.party.actors.map(({id,actor})=>[id,actor.prepared.has('Invisibility'),t.player.view(id).observation.visible.local.spells.includes('Mage Hand')]),
   bumps:""",
    )


def run(root, n):
    require(
        not root.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16,
        "external runs",
    )
    out = root / "march"
    out.mkdir(exist_ok=True)
    base = Path(second.prepare(root, "3A")[1])
    programs = {False: revise(root, base), True: revise(root, maps.marker(root, base))}
    driver = out / "march.mjs"
    if not driver.exists():
        driver.write_text(script())
    require(driver.read_text() == script(), "wrong march program")
    jobs = []
    wait = {}
    for q in assignments():
        key = digest(q)
        dest = out / (key + ".json")
        source = programs["map" in q]
        if dest.exists():
            x = json.loads(dest.read_bytes())
            require(
                x["q"] == q
                and x["runner"] == digest(script())
                and x["program"] == source.name,
                "obsolete march",
            )
            continue
        jobs.append(
            Job(
                key,
                [
                    "node",
                    "--v8-pool-size=1",
                    str(driver),
                    "3A",
                    str(source),
                    json.dumps(q),
                ],
                timeout=1000,
                env={"UV_THREADPOOL_SIZE": "1", "CONTACT_CONTROL": "continue"},
            )
        )
        wait[key] = (q, dest, source.name)
    print("fresh starts", len(jobs), flush=True)
    failed = []
    for r in run_jobs(jobs, n):
        if r.exitcode or r.error or r.stdout_truncated or r.timed_out:
            failed.append([r.key, r.stderr.decode(errors="replace")[:780]])
            if len(failed) == 1:
                print(failed, flush=True)
            continue
        a = json.loads(r.stdout)
        q, path, address = wait[r.key]
        require(a["q"] == q and a["rankEligible"] is False, "wrong condition")
        with path.open("xb") as f:
            f.write(encode(a | {"program": address, "runner": digest(script())}))
        print(
            q.get("map", "front"),
            q["window"],
            q["seed"],
            a["summary"]["at"],
            flush=True,
        )
    require(not failed, str(failed[:1]))


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
