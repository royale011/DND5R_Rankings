"""Build public simulation inputs and run the two physical domains without a prior release.

The output is a fresh measurement workspace, not a byte reconstruction of a
historical transfer or a replacement for signed publication manifests.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import gzip
import json
import os
from pathlib import Path
import subprocess
import sys
from .storage import ROOT, PUBLIC, checksum, write_json, read_only
from .reproduction.compat import matching_dependency, matching_inputs
from .damage.rebuild_inputs import RULE_ROOTS, authored_files, selected_controls
from .damage.named_cards import PERSONAL_ARCHIVE
from .damage.store import LANES
from .function.core import CONTROL_TASKS, controlled_prompts
from .function.route_revision import RANGED

SAMPLE = ("Monk", 2)
NAMED_SAMPLE = (RANGED, 6)


def job(module, *args):
    subprocess.run(
        [sys.executable, "-B", "-X", "utf8", "-m", "strength." + module, *map(str, args)],
        cwd=ROOT,
        env={**os.environ, "DND5R_SOURCE_ONLY_ROSTER": "1", "DND5R_RESOURCE_ARCHIVES": "0"},
        check=True,
    )


def check_sources(root=ROOT):
    def git(folder, *args):
        return subprocess.check_output(["git", "-C", str(folder), *args], text=True, encoding="utf8").strip()

    commits = {}
    for repo in RULE_ROOTS:
        start = root / repo
        if (
            not (start / ".git").exists()
            or Path(git(start, "rev-parse", "--show-toplevel")).resolve() != start.resolve()
        ):
            raise ValueError(f"Missing {repo}. Run git submodule update --init --recursive before building")
        commit = git(start, "rev-parse", "HEAD")
        if commit != git(root, "rev-parse", "HEAD:" + repo):
            raise ValueError(("Rule checkout does not match the pinned edition", repo))
        commits[repo] = commit
    controlled_prompts()
    return commits


def read(path):
    return json.loads(path.read_bytes())


def require_shared(folder, commits):
    audit = read(folder / "cold-input-receipt.json")
    if (
        audit.get("complete") is not True
        or audit["source_revisions"] != commits
        or any(
            audit[k]
            for k in ("read_editorial_checklist", "read_old_signed_sheets", "read_old_score_or_private_files")
        )
    ):
        raise ValueError("Expected a source-only resource catalog at the pinned revisions")
    for rel, h in audit["input_sha256s"].items():
        if not matching_dependency(rel, h, checksum(ROOT / rel)):
            raise ValueError(("Resource dependency changed", rel))
    for name, h in audit["output_files"].items():
        if checksum(folder / name) != h:
            raise ValueError(("Resource output changed", name))
    return len(audit["output_files"])


def inputs(shared, commits):
    from .reviews.original import INPUTS

    files = {p.relative_to(ROOT).as_posix() for p in authored_files(ROOT)}
    files.update(selected_controls(ROOT))
    files.update(
        (
            "strength/source_build.py",
            "strength/damage/cold_regions.py",
            "strength/function/model/region-editions.json",
        )
    )
    return dict(
        pinned=commits,
        resource_receipt=checksum(shared / "cold-input-receipt.json"),
        survey=checksum(CONTROL_TASKS),
        originals=checksum(INPUTS / "sources.json"),
        code={name: checksum(ROOT / name) for name in sorted(files)},
    )


def plan(work, shared, workers, trial):
    from .damage.rebuild import prepare as damage_plan
    from .function.rebuild import prepare as function_plan
    from .reviews.builds import manuscript_index
    from .damage.cold_regions import roster

    commits = check_sources()
    if not (shared / "cold-input-receipt.json").exists():
        job("resources.cold_build", shared, "--workers", workers)
    shards = require_shared(shared, commits)
    with closing(manuscript_index()) as db:
        cards = list(
            map(
                list,
                db.execute("SELECT identity,variant,level FROM build_level ORDER BY identity,variant,level"),
            )
        )
    if trial:
        cards = [r for r in cards if (r[0], r[2]) == NAMED_SAMPLE]
    if not cards:
        raise ValueError("No manuscript levels")
    keys, levels = ([SAMPLE[0]], [SAMPLE[1]]) if trial else (None, None)
    d = damage_plan(work / "damage", shared, identities=keys, levels=levels)
    f = function_plan(shared, work / "functions", identity=keys, levels=levels)
    source = inputs(shared, commits)
    result = dict(
        schema=1,
        trial=trial,
        inputs=source,
        resource_shards=shards,
        damage_cells=d["expected_cells"],
        function_plan=f["plan_id"],
        function_jobs=len(f["units"]),
        regional_windows=sum(8 * len(keys) for keys in roster(f).values()),
        shelf_levels=len(f["shelves"]),
        manuscripts=cards,
        named_damage=len(cards) * len(LANES),
        named_function=len(cards),
    )
    path = work / "source-plan.json"
    if path.exists():
        saved = read(path)
        if (not matching_inputs(saved["inputs"], source)
                or {**saved, "inputs": source} != result):
            raise ValueError("Different source selection. Use a separate output directory.")
        return saved
    write_json(path, result)
    return result


def verify_named(work, cards):
    from .damage.named_defender import valid_lanes
    from .damage.named_cards import card
    from .function.core import packed
    from .function.cold import coordinates
    import hashlib

    path = work / "named-damage"
    named = work / "named-functions"
    note = read(named / "named-0-of-1.json")
    index = {(q["identity"], q["variant"], q["level"]): q for q in note["rows"]}
    if len(index) != len(note["rows"]) or set(index) != set(map(tuple, cards)):
        raise ValueError("Incomplete named measurement plan")
    with (
        closing(read_only(path / PERSONAL_ARCHIVE)) as raw,
        closing(read_only(path / "damage-build-results.sqlite3")) as db,
    ):
        for key, q in index.items():
            k, v, lv = key
            proof = raw.execute(
                "select proof from build where id=? and variant=? and level=?", key
            ).fetchone()[0]
            if q["card_proof"] != proof or valid_lanes(db, *key, proof) != set(LANES):
                raise ValueError(("Invalid named lanes", key))
            directory = named / q["directory"]
            character = hashlib.sha256(packed(card(path, k, lv, v)).encode()).hexdigest()
            if character != q["character_sha"]:
                raise ValueError(key)
            scene = directory / "scenes.json.gz"
            ctrl = directory / "controlled.json.gz"
            if checksum(scene) != q["scene_sha256"] or checksum(ctrl) != q["control_sha256"]:
                raise ValueError(key)
            s = json.loads(gzip.decompress(scene.read_bytes()))
            c = json.loads(gzip.decompress(ctrl.read_bytes()))
            if (
                (c["id"], c["variant"], c["level"]) != key
                or (s["identity"], s["variant"], s["level"]) != key
                or s["character_sha"] != character
                or s["errors"]
                or s["samples"] != 512
                or len(s["absolute"]) != 112
                or {tuple(r[:-1]) for r in s["absolute"]}
                != {
                    ("day", i, int(team == "bard"), rep)
                    if kind == "day"
                    else ("field", i, b, int(locked), rep)
                    for kind, i, b, locked, team, rep in coordinates(lv)
                }
                or len(c["panel"]) != 11
                or any(len(r) != 4 for r in c["panel"])
                or [len(c[k]) for k in ("ward", "alarm", "civil", "joint")] != [16, 24, 6, 12]
            ):
                raise ValueError(("Incomplete named functional measurements", key))
    return len(index)


def execute(work, shared, config, workers):
    # Preparation is sequential. Workers receive disjoint sets of complete jobs.
    trial = config["trial"]
    opts = ["--identity", SAMPLE[0], "--levels", SAMPLE[1]] if trial else []
    job(
        "damage.rebuild",
        "run",
        "--shared",
        shared,
        "--output",
        work / "damage",
        "--json",
        work / "damage-run.json",
        *opts,
    )

    def partition(i):
        job("function.rebuild", "run", work / "functions", "--part", i, "--parts", workers)
        if config["regional_windows"]:
            job(
                "damage.cold_regions",
                work / "functions",
                work / "regional" / f"workers-{workers}",
                "--part",
                i,
                "--parts",
                workers,
            )

    with ThreadPoolExecutor(workers) as pool:
        list(pool.map(partition, range(workers)))
    write_json(work / "regional-schedule.json", dict(workers=workers))
    opts = ["--identity", RANGED, "--levels", NAMED_SAMPLE[1]] if trial else []
    job(
        "damage.rebuild",
        "named",
        "--shared",
        shared,
        "--refresh-cards",
        "--output",
        work / "named-damage",
        "--json",
        work / "named-run.json",
        *opts,
    )
    opts = ["--keys", RANGED, "--levels", NAMED_SAMPLE[1]] if trial else []
    job("function.cold_named", "--cards", work / "named-damage", "--output", work / "named-functions", *opts)


def verify(work, config):
    from .damage.rebuild import verify as verify_damage
    from .damage.cold_regions import verify as verify_regions
    from .function.rebuild import verify as verify_function

    edition = read(work / "damage-run.json")["edition"]
    d = verify_damage(work / "damage", edition)
    f = verify_function(work / "functions")
    if (
        not d["complete"]
        or not f["complete"]
        or d["signed"] != config["damage_cells"]
        or f["verified"] != config["function_jobs"]
        or f["plan"] != config["function_plan"]
    ):
        raise ValueError(("Incomplete simulation", d["signed"], f["verified"]))
    count = verify_named(work, config["manuscripts"])
    workers = read(work / "regional-schedule.json")["workers"]
    pairs = verify_regions(
        read(work / "functions/function-rebuild-plan.json"), work / "regional" / f"workers-{workers}"
    )
    if pairs != config["regional_windows"]:
        raise ValueError("Incomplete regional schedule")
    result = dict(
        complete=True,
        trial=config["trial"],
        scope="physical measurements only",
        plan=checksum(work / "source-plan.json"),
        resource_shards=config["resource_shards"],
        damage=d,
        function=f,
        regional_windows=pairs,
        named_levels=count,
        named_damage=count * 6,
    )
    write_json(work / "source-verified.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("plan", "run", "verify"))
    parser.add_argument("work", type=Path)
    parser.add_argument("--resources", type=Path, help="A verified catalog generated by resources.cold_build")
    parser.add_argument(
        "--trial", action="store_true", help="Only Monk 2 and the ranged expert 6, after resource generation"
    )
    parser.add_argument(
        "--workers", type=int, default=2, help="Resource and functional workers. DPR runs in its own process."
    )
    a = parser.parse_args()
    work = a.work.resolve()
    if (
        a.work.resolve() in (ROOT, ROOT.parent)
        or work.is_relative_to(PUBLIC.resolve())
        or (work / "release.json").exists()
        or a.workers < 1
    ):
        parser.error("Choose an unpublished work directory and a positive worker count")
    os.environ["DND5R_SOURCE_ONLY_ROSTER"] = "1"
    shared = (a.resources or work / "resources").resolve()
    if a.action == "verify":
        config = read(work / "source-plan.json")
        if a.trial != config["trial"]:
            parser.error("Use the matching trial/full selection")
        commits = check_sources()
        require_shared(shared, commits)
        if not matching_inputs(config["inputs"], inputs(shared, commits)):
            raise ValueError("Changed source inputs")
    else:
        config = plan(work, shared, a.workers, a.trial)
        print(json.dumps({k: v for k, v in config.items() if k not in ("inputs", "manuscripts")}), flush=True)
        if a.action == "plan":
            return
        execute(work, shared, config, a.workers)
    print(json.dumps(verify(work, config), ensure_ascii=False))


if __name__ == "__main__":
    main()
