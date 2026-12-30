"""Hold the chamber or approach the last actual sighting. No perfect pursuit."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import dens_entry as entry
from . import dens_repair as repair
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

NEW = (*entry.NEW, "dens_home.mjs", "dens_foes.mjs")
EDITS = entry.EDITS
ARMS = ("follow", "stay", "look")


def watch(files):
    install(
        files,
        "dens_inbound.mjs",
        [
            (
                "export function explore(h, world, recon)",
                "export function explore(h, world, recon, look)",
            ),
            (
                "        if (outcome || (!combat && join)) return;",
                """        if(outcome==='view')return look(v);
        if (outcome || (!combat && join)) return;""",
            ),
        ],
    )


def build(src, out, uid, native):
    parent = entry.build(src, out, uid, native)
    files = {k: (parent / k).read_bytes() for k in verify_bundle(parent, parent.name)}
    files.update({n: (HERE / n).read_bytes() for n in NEW})
    watch(files)
    install(
        files,
        "storm.mjs",
        [
            (
                "import {vaults}",
                "import {backEdges} from './dens_home.mjs';\nimport {vaults}",
            ),
            ("edges:[...trailEdges", "edges:[...backEdges,...trailEdges"),
        ],
    )
    install(
        files,
        "contest_day.mjs",
        [
            (
                "import {alternative}",
                "import {rescue} from './dens_home.mjs';\nimport {alternative}",
            ),
            (
                "  const recon=alternative(h);",
                "  const returning=rescue(h,world);const recon=alternative(h);",
            ),
            (
                "inside=explore(h,world,recon);",
                "inside=explore(h,world,recon,returning.inspect);",
            ),
            ("probe:inside.run,", "homeward:returning.run,probe:inside.run,"),
            (
                "adapters: [...inside.adapters",
                "adapters: [...returning.adapters,...inside.adapters",
            ),
        ],
    )
    install(
        files,
        "cove_west_run.mjs",
        [
            (
                "  console.log(JSON.stringify({seed:world.seed,first,probe}));",
                """  assert.ok(probe.join);
  const retreat=s.league.homeward(s,probe);
  console.log(JSON.stringify({seed:world.seed,first,probe,retreat}));""",
            )
        ],
    )
    return seal(out, files)


def schedule():
    eligible = json.loads((HERE / "dens_cases.json").read_bytes())
    for m, uid, native, rows in entry.schedule():
        jobs = []
        for seat, plan, job in rows:
            if plan != "owl" or job["world"]["seed"] not in eligible[m]:
                continue
            for name in ARMS:
                q = deepcopy(job)
                q["world"]["situation"]["response"] = name
                jobs.append((seat, name, q))
        yield m, uid, native, jobs


def protocol():
    return {
        n: sha((HERE / n).read_bytes())
        for n in (*NEW, "dens_return.py", "dens_entry.py", "dens_cases.json")
    }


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
