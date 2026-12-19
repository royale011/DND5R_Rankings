"""New route edition, keeping the old receipts reproducible as historical controls."""

import argparse
import json
from pathlib import Path

from . import treasury_boundary as edge
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

NEW = ("dens_board.mjs", "dens_board.json", "dens_eye.mjs")
PATCH = "treasury_track.mjs"
PUBLIC = edge.PUBLIC.with_name("dens-eye-20261216")


def attach(files):
    files.update({k: (HERE / k).read_bytes() for k in NEW})
    old = files[PATCH].decode()
    files[PATCH] = (
        old[: old.index("export function look(step, condition)")]
        + """export function look(step,condition){return sentries(step,condition,rule,ground.watchers);}
"""
    ).encode()
    install(
        files,
        PATCH,
        [
            (
                "const load =",
                "import {path as cleared,sentries}from './dens_eye.mjs';\nconst load =",
            ),
            ("rule.actions(line(a, b), 30)", "rule.actions(cleared(a,b,rule),30)"),
        ],
    )


def schedule():
    parent = edge.study.PUBLIC
    last = iter(
        map(json.loads, (parent / "deliveries.jsonl").read_bytes().splitlines())
    )
    add = iter(
        map(json.loads, (edge.PUBLIC / "outcomes.jsonl").read_bytes().splitlines())
    )
    native = {
        m: uid for m, ref, _, uid, _ in edge.study.run.parent.batches(False) if not ref
    }
    for (m, uid, rows), (k, _, prior) in zip(
        edge.paired(), edge.study.run.schedule(), strict=True
    ):
        require(m == k, "changed ruler")
        jobs = []
        for arm, q, first in prior:
            g, name, seed, _tag, ending = next(last)
            require((g, name, seed) == (m, arm, first["seed"]), "different start")
            jobs.append((arm, q, first, ending))
        for q, first, _ in rows:
            g, seed, _tag, ending = next(add)
            require((m, first["seed"]) == (g, seed), "different control")
            jobs.append(("edge", q, first, ending))
        yield m, uid, native[m], jobs
    require(next(last, None) is None and next(add, None) is None, "out of sync")


def protocol():
    return {n: sha((HERE / n).read_bytes()) for n in (*NEW, "dens_repair.py")}


def run(src, out, workers):
    require(
        not out.resolve().is_relative_to(ROOT)
        and not out.resolve().is_relative_to(src)
        and not (out / "complete.json").exists(),
        "external work",
    )
    out.mkdir(exist_ok=True, parents=True)
    tag = protocol()
    if not (out / "plan.json").exists():
        write(out / "plan.json", encode(tag))
    require(encode(tag) == (out / "plan.json").read_bytes(), "changed study")
    heads = []
    for m, uid, native, cases in schedule():
        clone(src, out, native)
        files = {k: (src / uid / k).read_bytes() for k in verify_bundle(src / uid, uid)}
        attach(files)
        program = seal(out, files)
        stamps = []
        for i in range(0, len(cases), 60):
            jobs = [q for _, q, _, _ in cases[i : i + 60]]
            dest = out / f"{program.name}-{i}.json"
            if not dest.exists():
                rows = edge.io.jobs(program, jobs, workers)
                write(dest, encode([digest(jobs), digest(rows), rows]))
            a, b, rows = json.loads(dest.read_bytes())
            require(
                len(jobs) == len(rows) and a == digest(jobs) and b == digest(rows),
                "bad replay",
            )
            for (_, q, base, last), r in zip(cases[i : i + 60], rows, strict=True):
                old = edge.study.check.prefix(base, q, r["initial"]["prior"], last)
                require(
                    r["last"] == last
                    and {**r["next"]["eye"], "log": []}
                    == {**old["next"]["eye"], "log": []},
                    "non-geometric change",
                )
            stamps.append([a, b])
            print(m, i + len(jobs), len(cases), flush=True)
        verify_bundle(program, program.name)
        heads.append([m, uid, program.name, stamps])
    write(out / "complete.json", encode([digest(tag), heads]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("dest", type=Path)
    p.add_argument("--workers", type=int, default=1)
    args = p.parse_args()
    run(args.source.resolve(), args.dest.resolve(), args.workers)
