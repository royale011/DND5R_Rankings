"""Paired companion intervention in the reference calendar, not a scoring release.

Keep each original scenario's other rules frozen. In particular this does not
import spell authorizations or corrected plans from new adventure experiments.
"""

from __future__ import annotations

import argparse
import gzip
import json
import math
import multiprocessing
import subprocess
import tempfile
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import lru_cache
from pathlib import Path

from strength.function import cold, kernel, named_scenes, official_plans
from strength.function.core import packed

from . import source_census, study_baseline
from .field_profiles import _pin, physical_set, require
from .live_pilot import HERE, ROOT, encode, sha, write

EDITION = "companion-calendar-v1"
MARK = "const helpers=['Guard','Guide'].map(j=>commoner(ref,j));helpers.forEach(readyCombat);"
DRIVER = "function_vector_driver.mjs"
SKILLS = "companion_skills.mjs"
CTX = None


def worker(work, cpus):
    global CTX
    _pin(cpus)
    CTX = cold.Cold(Path(tempfile.mkdtemp(prefix="runtime-", dir=work)))


@lru_cache(None)
def variant(root):
    original = json.loads((root / "function-engine.json").read_bytes())
    require(all(sha((root / name).read_bytes()) == h for name, h in original.items()), "unverified simulator")
    driver = (root / DRIVER).read_text()
    require(driver.count(MARK) == 1, "unreviewed companion assembly")
    # Install a separate, local runner. No edits to the frozen runtime.
    script = "import {companionSkills} from './companion_skills.mjs';\n" + driver.replace(
        MARK,
        """const helpers=['Guard','Guide'].map(j=>{
    const base=commoner(ref,j);
    if(spec.helperMode==='legacy')return base;
    if(spec.helperMode!=='declared')throw Error('missing companion version');
    return companionSkills(base);
  });helpers.forEach(readyCombat);""",
    )
    files = {**original, DRIVER: sha(script.encode()), SKILLS: sha((HERE / SKILLS).read_bytes())}
    target = root.parent / ("roles-" + sha(encode(files)))
    require(not target.exists(), "non-fresh role overlay")
    for name in files:
        data = (
            script.encode()
            if name == DRIVER
            else ((HERE / SKILLS) if name == SKILLS else (root / name)).read_bytes()
        )
        require(sha(data) == files[name], "changed calendar bytes")
        write(target / name, data)
    write(target / "function-engine.json", encode(files))
    return target


def inputs(store, key, course, level, named, samples, screen):
    if key.startswith("build:"):
        store.root = named
        store.ensure_world(1)
        store.ensure_program("standard")
        card, spec, labels = named_scenes.request(store, key, course, level, samples, historical=True)
        require((card["id"], card["variant"], card["level"]) == (key, course, level), "different manuscript")
        label = named_scenes.program_for(card)
        spec["jobs"] = [dict(j, seats=["candidate", "reference"]) for j in spec["jobs"] if j["kind"] == "day"]
        spec["screen"] = screen
    else:
        require(course == "same", "unrecognized regular career")
        request = cold.requested(store, key, level, "standard", {}, samples, screen)
        coords = [q for q in cold.coordinates(level) if q[0] == "day"]
        policy = "original"  # no release-specific Holy Nova optimization on either side
        label, spec = cold.one_packet(store, request, coords, plan=policy)
    plan = spec.pop("official_day_preparation", None)
    if plan:
        spec = official_plans.apply(spec, plan)
    jobs = spec["jobs"]
    require(
        len(jobs) == 20
        and len({(j["task"], j["team"], j["seed"]) for j in jobs}) == 20
        and all(
            j["seats"] == ["candidate", "reference"]
            and j["days"] == [j["task"]]
            and j["seed"] != j["train"]
            and j["policies"] == [0, 1, 2, 3]
            for j in jobs
        ),
        "not two arms, two seeds, five independent days",
    )
    return kernel.materialize(store, label, historical_named=True), spec


def invoke(root, spec):
    p = subprocess.run(
        ["node", "--v8-pool-size=1", root / DRIVER],
        input=packed(spec).encode(),
        cwd=ROOT,
        capture_output=True,
        timeout=600,
    )
    if p.returncode:
        raise ValueError(p.stderr.decode(errors="replace")[-1400:])
    return json.loads(p.stdout)


def extract(job, result, samples, screen):
    require(
        result["samples"] == samples
        and result["screen"] == screen
        and result["training_seed"] == job["train"]
        and result["seed"] == job["seed"],
        "wrong budget or seed",
    )
    compact = {}
    for id in ("candidate", "reference"):
        obs = result["seats"][id]
        vals = obs["mean"]
        require(
            len(vals) >= 13
            and all(math.isfinite(n) for n in vals)
            and all(-1e-9 <= x <= 1 + 1e-9 for x in vals[:6]),
            "unobserved outcomes",
        )
        compact[id] = dict(
            metrics=vals[:13], policy=obs["policy"], route=obs.get("routePolicy"), costs=obs.get("costs", {})
        )
    return compact


def run_case(store, task, named, samples, screen, verify=False):
    key, course, level = task
    root, spec = inputs(store, key, course, level, named, samples, screen)
    source = sha(packed(spec).encode())
    program = variant(root)
    jobs = spec["jobs"]
    arms = ["legacy", "declared"]

    def replay(modes):
        expanded = [dict(j, helperMode=mode) for mode in modes for j in jobs]
        result = invoke(program, {**spec, "jobs": expanded})
        require(len(result) == len(expanded), "partial panel")
        return {m: result[i * 20 : (i + 1) * 20] for i, m in enumerate(modes)}

    outputs = replay(arms)
    if verify:
        require(outputs["legacy"] == invoke(root, spec), "unmodified reference not reproduced")
        require(outputs == replay(arms[::-1]), "order-dependent participant state")
    rows = []
    for i, job in enumerate(jobs):
        measured = {m: extract(job, outputs[m][i], samples, screen) for m in arms}
        rows.append(
            dict(
                day=job["task"], team=job["team"], rep=i % 2, train=job["train"], seed=job["seed"], **measured
            )
        )
    return dict(
        case=task,
        source=source,
        parent=root.name,
        engine=program.name,
        rows=rows,
        checkedOrder=verify,
        rankingEligible=False,
    )


def row_path(work, task):
    return work / "cases" / (sha(encode(task)) + ".json.gz")


def submit(work, task, sources, n, screen):
    out = row_path(work, task)
    payload = run_case(CTX, task, sources / str(task[2]) / "named", n, screen)
    data = gzip.compress(encode(payload), compresslevel=2, mtime=0)
    out.parent.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=out.parent, delete=False) as f:
        f.write(data)
    Path(f.name).replace(out)
    return sha(encode(payload))


def roster(index, sources, levels, identities):
    release = study_baseline.publication()
    require(
        all(sha((index / k).read_bytes()) == h for k, h in release["index"]["verified_hashes"].items()),
        "different resource index",
    )
    regular = source_census.selected(index)
    declared = set(release["formal_only"])
    require(
        len(regular) + len(declared) == release["formal_count"] and not set(regular) & declared,
        "incomplete source identity list",
    )
    plan = json.loads((sources / "manifest.json").read_bytes())
    picked = set(identities or [*regular, *declared])
    require(picked <= set(regular) | declared and picked, "unknown identity")
    tasks = []
    for lv in levels:
        (row,) = [q for q in plan["levels"] if q["level"] == lv]
        data = (sources / str(lv) / "cards.jsonl").read_bytes()
        require(sha(data) == row["sha256"], "changed field cards")
        named = set()
        for line in data.splitlines():
            r = json.loads(line)
            if r["key"] in declared:
                named.add((r["key"], r["variant"]))
        require(len(named) == row["named"] and {k for k, _ in named} == declared, "lost manuscript")
        tasks.extend((k, v, lv) for k, v in sorted(named) if k in picked)
        tasks.extend(
            (k, "same", lv) for k, s in sorted(regular.items()) if k in picked and s["limit_level"] >= lv
        )
    require(tasks and len(tasks) == len(set(tasks)), "missing tasks or duplicate level")
    return tasks


def main():
    import time

    p = argparse.ArgumentParser(description=__doc__)
    for f in ("index", "cards", "work"):
        p.add_argument("--" + f, type=Path, required=True)
    p.add_argument("--levels", nargs="+", type=int, default=[3, 7, 11, 17])
    p.add_argument("--identities", nargs="+")
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--samples", type=int, default=64)
    p.add_argument("--screen", type=int, default=8)
    p.add_argument("--resume", action="store_true")
    a = p.parse_args()
    work = a.work.resolve()
    require(
        not any(work.is_relative_to(x.resolve()) for x in (ROOT, a.index, a.cards))
        and min(a.samples, a.screen) > 0,
        "new external work directory required",
    )
    cpus = physical_set(a.workers)
    all_cases = roster(a.index, a.cards, a.levels, a.identities)
    plan = encode(
        dict(
            edition=EDITION,
            cases=all_cases,
            samples=a.samples,
            screen=a.screen,
            model=sha(Path(__file__).read_bytes()),
            companion=sha((HERE / SKILLS).read_bytes()),
            cards=sha((a.cards / "manifest.json").read_bytes()),
            rankingEligible=False,
        )
    )
    if not a.resume:
        work.mkdir(parents=True)
        write(work / "plan.json", plan)
    require((work / "plan.json").read_bytes() == plan, "resume with identical inputs only")
    elapsed = time.monotonic()
    seen = {}
    failed = []
    pending = []
    for task in all_cases:
        out = row_path(work, task)
        if out.exists():
            blob = gzip.decompress(out.read_bytes())
            row = json.loads(blob)
            require(row["case"] == list(task) and len(row["rows"]) == 20, "incomplete checkpoint")
            seen[task] = sha(blob)
        else:
            pending.append(task)
    with ProcessPoolExecutor(
        a.workers, mp_context=multiprocessing.get_context("spawn"), initializer=worker, initargs=(work, cpus)
    ) as pool:
        futures = {pool.submit(submit, work, t, a.cards, a.samples, a.screen): t for t in pending}
        for future in as_completed(futures):
            task = futures[future]
            try:
                seen[task] = future.result()
            except Exception as error:
                print("incomplete", task, str(error)[:900], flush=True)
                failed.append(task)
                continue
            if len(seen) % 50 == 0:
                print(len(seen), len(all_cases), round(time.monotonic() - elapsed, 2), flush=True)
    require(not failed and len(seen) == len(all_cases), f"incomplete work, resume {len(failed)} failed cases")
    expected = encode(
        dict(
            plan=sha(plan),
            cases=len(seen),
            pairs=20 * len(seen),
            receipts=sha(encode([seen[t] for t in all_cases])),
            rankingEligible=False,
        )
    )
    if not (work / "receipt.json").exists():
        write(work / "receipt.json", expected)
    require(expected == (work / "receipt.json").read_bytes(), "changed calendar result")
    print(expected.decode())


if __name__ == "__main__":
    main()
