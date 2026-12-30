"""A limited alternative after reviewing failed approaches; test on separate starts."""

import argparse
import json
import tempfile
from pathlib import Path

from . import recovery_run as run
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

# No role or score may influence this set. New blocks use the same
# environment and do not constitute a second published adventure.
VALIDATION = tuple(i + j for i in (4635097, 4974221) for j in range(64))
POLICIES = (*run.FRONT, "nearby")


def child(base, address, work):
    require(not work.resolve().is_relative_to(ROOT), "external experiment directory")
    files = {k: (base / k).read_bytes() for k in verify_bundle(base, address)}
    files["adventure/recovery_nearby.mjs"] = (HERE / "recovery_nearby.mjs").read_bytes()
    install(
        files,
        "adventure/recovery_muster.mjs",
        [
            (
                "export function muster(policy) {",
                """import {nearby} from './recovery_nearby.mjs';
export function muster(policy) {
  if(policy==='nearby')return nearby(muster('medic'));""",
            )
        ],
    )
    manifest = encode({n: sha(b) for n, b in files.items()})
    out = work / sha(manifest)
    if not out.exists():
        with tempfile.TemporaryDirectory(dir=work) as path:
            for k, v in files.items():
                write(Path(path) / "current" / k, v)
            write(Path(path) / "current/manifest.json", manifest)
            (Path(path) / "current").rename(out)
    verify_bundle(out, out.name)
    return out


def main(work, workers):
    require(not work.is_relative_to(ROOT), "external output required")
    root = work / "additional"
    root.mkdir()
    origin = json.loads((work / "run.json").read_bytes())
    rows = run.read(work / "opening.jsonl")
    require(origin["table"] == digest(rows), "wrong experiment")
    require(not {v["seed"] for v in rows} & set(VALIDATION), "reused confirmation")
    records = []
    keys = {}
    further = []
    for m in run.MODES:
        addr = origin["versions"][m]
        folder = child(work / "episodes" / addr, addr, root)
        keys[m] = folder.name
        new = [
            {"choice": m, "policy": p, "seed": n, "plan": "stand"}
            for p in POLICIES
            for n in VALIDATION
        ]
        extra = [
            {"choice": m, "policy": "nearby", "seed": r["seed"], "plan": "stand"}
            for r in rows
            if r["choice"] == m and r["policy"] == "prior"
        ]
        shots = run.jobs(folder, extra + new, workers)
        require(
            all(
                all(x[k] == v for k, v in q.items())
                for x, q in zip(shots, extra + new, strict=True)
            ),
            "changed cases",
        )
        write(root / (m + ".jsonl"), run.batch.lines(shots))
        records.extend(shots)
        candidates = [
            q
            for q in shots
            if q["policy"] == "nearby"
            and q["first"] == "await-recovery"
            and q["credit"]["halfUnits"][0] != q["credit"]["halfUnits"][1]
        ]
        actions = [
            {
                "choice": m,
                "policy": "nearby",
                "seed": r["seed"],
                "plan": p,
                "detail": True,
            }
            for r in candidates
            for p in ("wake", "low", "ten", "repeat", "noDeal")
        ]
        more = run.jobs(folder, actions, workers, True) if actions else []
        require(
            all(
                x["prefix"] == q["prefix"]
                for q in candidates
                for x in more
                if x["seed"] == q["seed"]
            ),
            "branch mismatch",
        )
        further.extend(more)
        verify_bundle(folder, folder.name)
        print(m, len(shots), len(more), flush=True)
    write(root / "actions.jsonl", run.batch.lines(records))
    write(root / "consequences.jsonl", run.batch.lines(further))
    write(
        root / "additional.json",
        encode(
            {
                "eligible": False,
                "packages": keys,
                "observations": digest(records),
                "endings": digest(further),
            }
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("--workers", type=int, default=1)
    args = p.parse_args()
    main(args.work.resolve(), args.workers)
