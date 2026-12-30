"""Read the end of each original day without changing the trained choice or award."""

import argparse
import gzip
import json
import multiprocessing
import os
import shutil
import subprocess
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from pathlib import Path

from strength.physical_workers import physical_cpus

from .field_profiles import require
from .live_pilot import ROOT, encode, sha, write
from .validation import digest

SAMPLES = 32
SCREEN = 8
SEATS = ("candidate", "reference")
DRIVER = "function_vector_driver.mjs"
LEVEL_ORDER = (3, 10, 13, 19, 1, 5, 11, 17, 4, 8, 15, 20, 2, 6, 12, 18, 7, 9, 14, 16)


def subjects():
    from .roster_review import study_publication
    release = study_publication()
    require(
        release["complete"] and release["roster"] == 574, "unexpected public roster"
    )
    return sorted(release["verified_files"])


def builds(folder):
    from strength.damage import named_cards as cards
    from strength.release import hydrate

    if not folder.exists():
        folder.mkdir(parents=True)
        rules = hydrate(
            patterns=(
                "resource-manifest.json",
                "resource-index.sqlite3",
                "public-scope.csv",
            ),
            destination=folder / "rules",
            deep=True,
        )
        cards.build_cards(folder, original_inputs=True, source_dir=rules)
    with closing(cards.connection(folder / cards.PERSONAL_ARCHIVE)) as db:
        return [
            tuple(x)
            for x in db.execute(
                "select id,variant,level,proof from build order by id,variant,level"
            )
        ]


def roster(context, printed):
    entries = []
    for who in subjects():
        if who.startswith("build:"):
            entries.extend((k, v, l, h) for k, v, l, h in printed if k == who)
        else:
            entries.extend(
                (who, "", lv, "") for lv in range(1, context.names[who]["cap"] + 1)
            )
    require(
        {t[0] for t in entries} == set(subjects())
        and len(set(entries)) == len(entries) == 11260,
        "roster drift",
    )
    return sorted(entries, key=lambda x: (LEVEL_ORDER.index(x[2]), x[0], x[1]))


def observe(source):
    edits = [
        (
            "function dayRoll(policy,seat,ix,seed){",
            "let endRows=null;\nfunction dayRoll(policy,seat,ix,seed){",
        ),
        (
            "const start=trace?d.party.map(snap):null;",
            "const enrolled=endRows?[...d.party]:null;\n    const start=trace?d.party.map(snap):null;",
        ),
        (
            "values.push(...metrics);previous=d;",
            """if(endRows){
      if(enrolled.length!==4 || new Set(enrolled).size!==4 || d.party.length!==4 || !enrolled.every(a=>d.party.includes(a)))
        throw Error('roster changed');
      const states=enrolled.map(a=>{
        if(!Number.isFinite(a.hp)||a.hp<0||(a.dead&&a.hp>0))return '?';
        if(a.dead)return 'D';
        if(a.hp>0)return 'A';
        return a.stable?'S':'U';
      }).join('');
      if(!Number.isFinite(metrics[0])||metrics[0]<0||metrics[0]>1+1e-9)throw Error('delivery outside bounds');
      endRows.push([metrics[0],states]);
    }
    values.push(...metrics);previous=d;""",
        ),
        (
            "const sums=[],paths=[],costs={};",
            "const sums=[],paths=[],costs={};endRows=[];",
        ),
        (
            "delete world.sceneCount;all[seat]={policy,",
            "const observed=endRows;endRows=null;delete world.sceneCount;all[seat]={observed,policy,",
        ),
    ]
    for before, after in edits:
        require(source.count(before) == 1, "unknown day program " + before)
        source = source.replace(before, after)
    return source


def executable(ctx, kind, programs):
    from strength.function.kernel import materialize

    if kind not in programs:
        origin = materialize(ctx, kind, historical_named=True)
        code = observe((origin / DRIVER).read_text()).encode()
        derived = ctx.workspace / "observer" / origin.name
        if not derived.exists():
            shutil.copytree(origin, derived)
        script = derived / "day_end.mjs"
        if not script.exists():
            write(script, code)
        require(sha(script.read_bytes()) == sha(code), "stale observer")
        programs[kind] = (origin, script, sha(code))
    return programs[kind]


def make(ctx, entry):
    from strength.function import cold, named_scenes

    who, variant, lv, _ = entry
    if not variant:
        req = cold.requested(ctx, who, lv, "standard", {}, SAMPLES, SCREEN)
        dims = [d for d in cold.coordinates(lv) if d[0] == "day"]
        kind, spec = cold.one_packet(ctx, req, dims)
    else:
        ctx.ensure_world(1)
        ctx.ensure_program("standard")
        item, spec, _ = named_scenes.request(ctx, who, variant, lv, SAMPLES, historical=True)
        kind = named_scenes.program_for(item)
        spec["jobs"] = [j for j in spec["jobs"] if j["kind"] == "day"]
        for j in spec["jobs"]:
            j["seats"] = list(SEATS)
        spec["screen"] = SCREEN
    require(
        not spec.get("official_day_preparation")
        and spec["samples"] == SAMPLES
        and spec["screen"] == SCREEN
        and len(spec["jobs"]) == 20,
        "changed protocol",
    )
    return kind, spec


def node(script, source):
    p = subprocess.run(
        ["node", "--v8-pool-size=1", str(script)],
        input=source,
        capture_output=True,
        timeout=120,
        check=False,
    )
    require(
        p.returncode == 0, "day execution " + p.stderr.decode(errors="replace")[-1200:]
    )
    return json.loads(p.stdout)


def observe_one(ctx, entry, programs, control):
    kind, spec = make(ctx, entry)
    origin, script, code = executable(ctx, kind, programs)
    packet = encode(spec)
    results = node(script, packet)
    if control:
        raw = node(origin / DRIVER, packet)
        plain = [
            {
                **r,
                "seats": {
                    s: {k: v for k, v in a.items() if k != "observed"}
                    for s, a in r["seats"].items()
                },
            }
            for r in results
        ]
        require(raw == plain, "observer changed original day")
    observations = []
    for job, result in zip(spec["jobs"], results, strict=True):
        require(
            job["days"] == [job["task"]]
            and job["train"] != job["seed"]
            and result["seed"] == job["seed"],
            "unpaired opening",
        )
        pairs = []
        for k in SEATS:
            r = result["seats"][k]
            data = r["observed"]
            require(
                len(data) == SAMPLES
                and abs(sum(x[0] for x in data) / len(data) - r["mean"][0]) < 1e-9,
                "mismatched terminal data",
            )
            pairs.append([r["policy"], r["routePolicy"], data])
        observations.append(
            [job["task"], job["team"], job["seed"], job["train"], *pairs]
        )
    return {
        "entry": entry,
        "driver": code,
        "program": origin.name,
        "kind": kind,
        "control": control,
        "packet": sha(packet),
        "observations": observations,
        "rankEligible": False,
    }


def lane(root, cpu, items, run):
    from strength.function.cold_context import Cold

    if hasattr(os, "sched_setaffinity"):
        os.sched_setaffinity(0, {cpu})
    for k in (
        "UV_THREADPOOL_SIZE",
        "OMP_NUM_THREADS",
        "OPENBLAS_NUM_THREADS",
        "MKL_NUM_THREADS",
    ):
        os.environ[k] = "1"
    programs = {}
    seen = set()
    bad = []
    target = root / "observations"
    with Cold(root / "workers" / str(cpu)) as ctx:
        ctx.root = root / "cards"
        for i, entry in enumerate(items):
            f = target / (digest(entry) + ".json.gz")
            if f.exists():
                prior = json.loads(gzip.decompress(f.read_bytes()))
                require(
                    prior["run"] == run
                    and digest(prior["result"]) == prior["proof"]
                    and tuple(prior["result"]["entry"]) == entry,
                    "broken continuation",
                )
                if prior["result"]["control"]:
                    seen.add(prior["result"]["kind"])
                continue
            try:
                kind = "named" if entry[1] else ctx.executable(entry[0], entry[2])
                check = kind not in seen
                r = observe_one(ctx, entry, programs, check)
                seen.update((r["kind"], kind))
                obj = {"run": run, "result": r, "proof": digest(r)}
                tmp = f.with_suffix(".part")
                tmp.write_bytes(gzip.compress(encode(obj), compresslevel=2, mtime=0))
                tmp.replace(f)
            except (
                ValueError,
                KeyError,
                RuntimeError,
                OSError,
                subprocess.SubprocessError,
                LookupError,
            ) as e:
                bad.append((entry, str(e)[-700:]))
                print("failed", cpu, entry[:3], str(e)[-350:], flush=True)
                if len(bad) >= 12:
                    break
            if (i + 1) % 100 == 0:
                print("progress", cpu, i + 1, len(items), flush=True)
    return bad


def run(root, workers, pilot=False):
    from strength.function.cold_context import Cold

    root = root.resolve()
    require(not root.is_relative_to(ROOT), "keep trials outside the repository")
    cpus = physical_cpus()
    require(0 < workers <= len(cpus), "physical cores only")
    printed = builds(root / "cards")
    with Cold(root / "roster") as ctx:
        entries = roster(ctx, printed)
        if pilot:
            d = {}
            for e in entries:
                if e[2] in (3, 10, 13, 19):
                    d.setdefault(
                        (e[2], ctx.executable(e[0], e[2]) if not e[1] else "named"), e
                    )
            entries = list(d.values()) + [
                e
                for e in entries
                if e[2] == 10
                and (e[1] or e[0] in ("Wizard", "Cleric", "Fighter", "Bard"))
            ]
            entries = list(dict.fromkeys(entries))
    plan = {
        "entries": entries,
        "runner": sha(Path(__file__).read_bytes()),
        "samples": SAMPLES,
        "screen": SCREEN,
        "rankEligible": False,
        "pilot": pilot,
    }
    address = digest(plan)
    if not (root / "plan.json").exists():
        write(root / "plan.json", encode(plan))
    require((root / "plan.json").read_bytes() == encode(plan), "different previous run")
    (root / "observations").mkdir(exist_ok=True)
    print("planned", len(entries), address, flush=True)
    with ProcessPoolExecutor(
        max_workers=workers, mp_context=multiprocessing.get_context("spawn")
    ) as pool:
        tasks = [
            pool.submit(lane, root, cpus[i], entries[i::workers], address)
            for i in range(workers)
        ]
        errors = [e for task in tasks for e in task.result()]
    print("failed count", len(errors), flush=True)
    require(not errors, "unresolved observations")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("work", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--pilot", action="store_true")
    args = parser.parse_args()
    run(args.work, args.workers, args.pilot)
