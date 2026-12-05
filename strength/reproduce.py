"""Rebuild a complete isolated publication from rules, completed jobs or the public physical checkpoint."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import os, subprocess, sys
from .storage import PUBLIC, ROOT, checksum, write_json
from .source_build import job
from .reproduction.archive import AUTHORED
from .reproduction.catalog import restore
from .reproduction.checks import audit_site
from .reproduction.compile import initialize, matrices
from .reproduction.facets import write_tiers, write_functions
from .reproduction.fresh import collect
from .reproduction.observations import read, verify_bundle
from .reproduction.reader import Measurements
from .reproduction.site import create_tree, git

CHECKPOINT = PUBLIC / "inputs/physical-v1"


def compile_work(raw, resources, stage):
    if stage.exists() and any(stage.iterdir()):
        raise ValueError("The stage must be empty")
    initialize(resources, stage)
    with Measurements(raw, stage) as reader:
        proof = matrices(reader, stage)
        proof["dpr_rows"] = write_tiers(stage, reader)
        proof["function_rows"] = write_functions(stage, reader)
    proof["measurements"] = checksum(raw / "observations.json")
    proof["commit"] = git(ROOT, "rev-parse", "HEAD")
    proof["authored"] = {
        p.relative_to(AUTHORED).as_posix(): checksum(p)
        for p in sorted(AUTHORED.rglob("*"))
        if p.is_file() and p.name != "registry.json.gz"
    }
    proof["inputs"] = {
        name: checksum(resources / name) for name in ("resource-manifest.json", "public-scope.csv")
    }
    proof["outputs"] = {p.name: checksum(p) for p in sorted(stage.iterdir()) if p.is_file()}
    proof["resource_index"] = checksum(resources / "resource-index.sqlite3")
    write_json(stage / "matrices.json", proof)
    return proof


def render(stage, raw, destination):
    proof = read(stage / "matrices.json")
    if (
        proof["measurements"] != checksum(raw / "observations.json")
        or proof["commit"] != git(ROOT, "rev-parse", "HEAD")
        or any(checksum(AUTHORED / name) != h for name, h in proof["authored"].items())
        or any(checksum(stage / name) != h for name, h in proof["outputs"].items())
        or proof["resource_index"] != checksum(stage / "resource-index.sqlite3")
    ):
        raise ValueError("Changed inputs or wrong publication stage")
    site = create_tree(destination)
    subprocess.run(
        [sys.executable, "-B", "-X", "utf8", "-u", "-m", "strength.reproduction.site", str(stage), str(raw)],
        cwd=site,
        check=True,
    )
    return site


def verify(site, compare=False):
    for module, opts in (
        ("reviews.publication", ["--boards"]),
        ("repeatability", ["--check"]),
        ("influence", ["--check"]),
        ("weight_preview", ["--check"]),
    ):
        subprocess.run(
            [sys.executable, "-B", "-X", "utf8", "-m", "strength." + module, *opts],
            cwd=site,
            check=True,
            stdout=subprocess.DEVNULL,
        )
    return audit_site(site, compare=compare)


def run(args):
    os.environ["DND5R_SOURCE_ONLY_ROSTER"] = "1"
    work = args.work.resolve()
    if (
        work in (ROOT, ROOT.parent)
        or work.is_relative_to((ROOT / "Rankings").resolve())
        or work.is_relative_to(PUBLIC.resolve())
        or work.is_relative_to((ROOT / "homebrews").resolve())
    ):
        raise ValueError("Use an isolated public working directory")
    site = work / "site"
    if args.action == "verify":
        if args.jobs or args.resources or args.checkpoint:
            raise ValueError("verify takes a completed publication workspace")
        return verify(site, args.compare)
    private = (ROOT / "homebrews").resolve()
    if any(x is not None and x.resolve().is_relative_to(private) for x in (args.jobs, args.resources)):
        raise ValueError("Use public source jobs and resources")
    if site.exists():
        raise FileExistsError("Publication already exists; verify it or choose a new workspace")
    if args.workers < 1:
        raise ValueError("Need a positive worker count")
    work.mkdir(exist_ok=True, parents=True)
    if args.checkpoint:
        if args.resources:
            raise ValueError("The fixed checkpoint includes its printed source registry")
        from .function.dread_revision import patched
        raw = patched(CHECKPOINT, work / "corrected-checkpoint")
        resources = restore(AUTHORED / "registry.json.gz", work / "registry")
    else:
        tasks = args.jobs.resolve() if args.jobs else work / "jobs"
        resources = args.resources.resolve() if args.resources else tasks / "resources"
        if not args.jobs:
            job("source_build", "run", tasks, "--resources", resources, "--workers", args.workers)
        raw = work / "observations"
        collect(tasks, resources, raw, args.workers)
    meta = verify_bundle(raw)
    stage = work / "compiled"
    signature = checksum(raw / "observations.json")
    if (stage / "matrices.json").exists():
        proof = read(stage / "matrices.json")
        if proof["resource_index"] != checksum(resources / "resource-index.sqlite3") or any(
            checksum(resources / name) != h for name, h in proof["inputs"].items()
        ):
            raise ValueError("Different resources for the completed stage")
    else:
        if stage.exists() and any(stage.iterdir()):
            raise ValueError("Incomplete stage; keep it for diagnosis and choose another destination")
        compile_work(raw, resources, stage)
    site = render(stage, raw, site)
    result = verify(site, args.compare)
    write_json(
        work / "reproduction.json",
        dict(
            complete=True,
            source=meta["origin"],
            measurement_sha256=signature,
            verified_against_reference=args.compare,
            **result,
        ),
    )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "verify"))
    parser.add_argument("work", type=Path)
    start = parser.add_mutually_exclusive_group()
    start.add_argument(
        "--jobs", type=Path, help="Previously completed full strength.source_build working directory"
    )
    start.add_argument(
        "--checkpoint", action="store_true", help="Start with the unweighted public measurement fixture"
    )
    parser.add_argument("--resources", type=Path, help="External resource directory used by the jobs")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument(
        "--compare",
        action="store_true",
        help="Compare completed outputs against the reference edition's fingerprints",
    )
    args = parser.parse_args()
    print(json.dumps(run(args), ensure_ascii=False))


if __name__ == "__main__":
    main()
