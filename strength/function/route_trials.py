"""Paired confirmations for shared positions and separately timed job/encounter changes."""

from __future__ import annotations
import argparse, gzip, json, math, sqlite3, time, traceback, os
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from functools import lru_cache
from pathlib import Path
from unittest.mock import patch
from .core import REF, FIXED, packed, tier, sha, LINKED
from .store import FunctionStore
from .kernel import materialize
from .replay import packet, execute, options, envelope
from .scene_remeasure import digest, paid_arms
from .route_revision import RANGED
from .rules import BANNERS
from strength.storage import PUBLIC, atomic_bytes, write_json

PARENT = "v2.41.4-strength-7d59715616171aff"
BASE = PUBLIC / "local" / PARENT
DEFEND = {"Fighter", "Monk", "Rogue", "Barbarian", "Expert Sidekick", "Warrior Sidekick", "Gunslinger"}
RANGER_DAYS = {5, 8, 11, 13, 16, 18, 19}


def init():
    global f
    f = FunctionStore(BASE)
    f.route_revision = True
    f.prepared = lru_cache(3500)(
        lambda k, l, w, s, *, cohort: tuple(FunctionStore.prepared(f, k, l, w, s, cohort=cohort))
    )
    f.env_names = {i: k for k, i in f.envs.items()}
    # These bundles are compiled from the edition recipes. Reuse the compiled
    # scripts across workers without mutating the signed parent database.
    cache = os.environ.get("ROUTE_PROGRAMS")
    if cache:
        meta = sqlite3.connect(":memory:", uri=True)
        f.meta.backup(meta)
        f.meta.close()
        f.meta = meta
        meta.row_factory = sqlite3.Row
        meta.execute("ATTACH DATABASE ? AS extras", (Path(cache).resolve().as_uri() + "?mode=ro",))
        meta.execute("INSERT INTO executable SELECT * FROM extras.executable")
        meta.commit()
        meta.execute("DETACH DATABASE extras")


def program(task, spec, label):
    # The auxiliary print editions predate the general on-demand replay
    # bundle. Their Evasion, mobility and chosen subclass features still apply.
    lv, co, k, en, v, kind = task
    if not co or v or label != "standard":
        return label
    cls = f.names[k]["class_name"]
    if k.startswith("base:@shelf/"):
        cls = k.split("/")[1]
    if cls == "Ranger (Ambuscade)":
        return "ambuscade"
    if k == "Tamer/Splicer/HelianasGuidetoMonsterHunting" and lv >= 7:
        return "specialist"
    if k == "Illrigger/Hellspeaker/IllriggerRevised" and lv >= 11:
        for q in spec["profiles"]:
            if q["cls"] == cls:
                q["publication"]["residual"] = True
        return "residual"
    if cls not in ("Gunslinger", "Expert Sidekick", "Ranger (Revised)"):
        return label
    if lv < (8 if cls == "Ranger (Revised)" else 2):
        return label
    for q in spec["profiles"]:
        if q["cls"] == cls and q.get("publication"):
            q["publication"]["residual"] = True
            if cls == "Gunslinger" and lv >= 7:
                q["publication"]["residualEvasion"] = True
    return "mobility"


def register_extra(label):
    if f.meta.execute("select 1 from executable where id=? limit 1", (label,)).fetchone():
        return
    from .source_programs import register
    from ..resources.cold_cards import modules

    os.environ.setdefault("DND5R_SOURCE_ONLY_ROSTER", "1")
    modules()
    m = sqlite3.connect(":memory:")
    f.meta.backup(m)
    f.meta.close()
    f.meta = m
    m.row_factory = sqlite3.Row
    register(m, label)
    m.commit()


def tasks():
    with FunctionStore(BASE) as store:
        for lv in [14, 18, 6, 10, 1, 2, 3, 4, 5, 7, 8, 9, 11, 12, 13, 15, 16, 17, 19, 20]:
            db = store.shards[tier(lv)]
            for co, actor, env in db.execute(
                "select cohort,actor,env from field where lv=? and job=10 and branch=0 and mode=0 order by cohort,actor,env",
                (lv,),
            ):
                k = store._auditor_names[actor]
                # Paid scratch seats are measured inside the owning portfolio
                # by paid_arms, never as a separate candidate or comparator.
                if k.endswith("@paid-drops"):
                    continue
                yield lv, co, k, env, "", "field"
                cls = store.names[k]["class_name"]
                if k.startswith("base:@shelf/"):
                    cls = k.split("/")[1]
                if (lv >= 17 and (cls in DEFEND or k == REF)) or (5 <= lv <= 10 and cls in ("Warlock", REF)):
                    yield lv, co, k, env, "", "day"
        with closing(
            sqlite3.connect((BASE / "function-builds.sqlite3").resolve().as_uri() + "?mode=ro", uri=True)
        ) as db:
            for key, v, l in db.execute(
                "select identity,variant,level from build order by level,identity,variant"
            ):
                yield l, 1, key, 0, v, "field"
                if key == RANGED and l >= 6 or l >= 17 or 5 <= l <= 10 and "魔契师" in key:
                    yield l, 1, key, 0, v, "day"


def coords(k, lv, kind, classes):
    t = tier(lv)
    if kind == "day":
        days = set()
        if t == 4 and any(cls in DEFEND and value >= 2 for cls, value in classes.items()):
            days.update((15, 18))
        if t == 2 and classes.get("Warlock", 0) >= 2:
            days.add(9)
        if k == REF:
            days.update((15, 18) if t == 4 else (9,))
        if k == RANGED and lv >= 6:
            days.update(i for i in RANGER_DAYS if i // 5 + 1 == t)
        return [(i, 0) for i in sorted(days)]
    jobs = {(9, 0), (10, 0), (11, 0), (11, 1)}
    if t == 3:
        jobs.add((8, 1))
    if classes.get("Ranger", 0) >= 6 and t == 2:
        jobs.update(((12, 1), (14, 0)))
    if "Fighter" in classes or "Warrior Sidekick" in classes or k == REF:
        jobs.update(((6, 0), (6, 1)))
    if k == RANGED and lv >= 6:
        jobs.update(((8, 0), (14, 1), (16, 0), (16, 1)))
    return sorted(jobs)


def named_inputs(store, key, v, lv):
    from .named_scenes import request, program_for
    from .named_results import ManuscriptReader
    from . import named_profiles, named_loadout

    source, spec, _ = request(store, key, v, lv, 512)
    if key == RANGED and lv >= 6:
        with patch.object(
            named_profiles, "literary", lambda card: named_loadout.literary(card, ranger_skill=None)
        ):
            old = named_profiles.raw(source, spec["world"])
        ix = len(spec["profiles"])
        spec["profiles"].append(old)
        spec["families"]["prior"] = [[[[[ix], 1.0]] for _ in range(4)] for _ in range(4)]
        spec["identities"]["prior"] = key
    with ManuscriptReader(BASE, key, v) as b:
        ds, fs, _ = b._data(1, b.alias, lv, "standard", 0)
    return program_for(source), spec, ds, fs, source["levels"]


def prepare(task):
    lv, co, k, en, v, kind = task
    day = kind == "day"
    env = f.env_names[en]
    role = "candidate"
    n = 512 if co else 2048
    if v:
        label, spec, ds, fs, classes = named_inputs(f, k, v, lv)
    else:
        ds, fs, _ = f._data(co, k, lv, env, 2)
        cls = f.names[k]["class_name"]
        classes = {cls: lv}
        if k.startswith("base:@shelf/"):
            classes = {k.split("/")[1]: lv}
        opt = options(envelope({}))
        if cls == "Warlord" and k.removesuffix(LINKED).endswith("/KT-CLL") and lv >= 5:
            opt["flags"] = opt["before_flags"] = set(BANNERS)
        who = REF if k == FIXED else k
        if k in (REF, FIXED):
            role = "reference" if k == REF else "bard"
        label, spec = packet(
            f,
            who,
            lv,
            env,
            "mixed",
            opt,
            task=f"day.{(tier(lv) - 1) * 5}" if day else "field.10.0",
            samples=n,
            screen=48 if co else (160 if day else 128),
            trace_samples=0,
            cohort=co,
        )
    shares = paid_arms(f, k, lv, spec) if co == 0 and k + "@paid-drops" in f.names else {role: 1.0}
    if not co and (5 <= lv <= 10) and "Ranger" in classes and shares.get("paid"):
        # Field 12B grants a long-rest preparation. The original paid arm
        # must be split before sampling, just as for the two short windows.
        _, extra = packet(
            f,
            k + "@paid-drops",
            lv,
            "standard",
            "mixed",
            options(envelope({})),
            task="field.12.1",
            cohort=0,
            trace_samples=0,
        )
        ix = {packed(q): i for i, q in enumerate(spec["profiles"])}
        for win in (2, 3):
            for st in range(4):
                y = {
                    tuple(ix[packed(extra["profiles"][j])] for j in ids): w
                    for ids, w in extra["families"]["candidate"][win][st]
                }
                base = [
                    [ids, (m - shares["paid"] * y.get(tuple(ids), 0)) / shares["base"]]
                    for ids, m in spec["families"]["candidate"][win][st]
                ]
                base = [(i, w) for i, w in base if w > 1e-12]
                if abs(sum(w for _, w in base) - 1) > 1e-9:
                    raise ValueError("Unmatched Ranger long-rest portfolio")
                spec["families"]["base"][win][st] = base
                spec["families"]["paid"][win][st] = list(y.items())
    jobs = []
    expect = []
    for i, b in coords(k, lv, kind, classes):
        if day:
            for sh in (0, 1):
                for rep, seed in enumerate((870251, 431887 if co else 1208749)):
                    jobs.append(
                        dict(
                            kind="day",
                            task=i,
                            days=[i],
                            team=("mixed", "bard")[sh],
                            seed=seed,
                            train=913991 if co and rep else 290117,
                            policies=[0, 1, 2, 3],
                        )
                    )
                    row = ds[i, sh, rep]
                    expect.append(
                        [
                            row[x]
                            for x in (
                                "success",
                                "combat",
                                "civil",
                                "primary_rate",
                                "secondary_rate",
                                "both_rate",
                            )
                        ]
                    )
        else:
            for rep, seed in enumerate((1512201, 8804107)):
                jobs.append(
                    dict(kind="field", task=i, branch=b, locked=False, seed=seed, train=492713, policies=[0])
                )
                expect.append([fs[i, b, 0]["ab"[rep]]])
    spec.update(
        jobs=[
            dict(
                job,
                routes=flag,
                seats=(["prior"] if not flag and "prior" in spec["families"] else list(shares)),
            )
            for flag in (False, True)
            for job in jobs
        ]
    )
    label = program(task, spec, label)
    if label in ("ambuscade", "specialist", "residual", "mobility", "incoming"):
        register_extra(label)
    return label, spec, jobs, expect, shares


def run(task, reuse=None):
    lv, co, k, en, v, kind = task
    label, spec, jobs, prior, shares = prepare(task)
    if not jobs:
        return dict(task=task, rows=[], errors=[], skip="no qualifying class level")
    program = materialize(f, label).name
    sig = digest(spec)
    if reuse:
        path = reuse / (digest(task)[:24] + ".gz")
        if path.is_file():
            old = json.loads(gzip.decompress(path.read_bytes()))
            if (
                old["task"] == list(task)
                and not old["errors"]
                and old.get("program") == program
                and old.get("input") == sig
                and old["shares"] == shares
                and [r[1] for r in old["rows"]] == prior
            ):
                return old
    result = execute(f, (label, spec))

    def combine(item):
        data = item["seats"]
        if len(data) == 1:
            return next(iter(data.values()))
        return dict(
            mean=[
                math.fsum(q * data[arm]["mean"][i] for arm, q in shares.items())
                for i in range(len(data["base"]["mean"]))
            ],
            costs={
                n: math.fsum(q * data[arm]["costs"].get(n, 0) for arm, q in shares.items())
                for n in sorted(set().union(*(e["costs"] for e in data.values())))
            },
            policy={a: x["policy"] for a, x in data.items()},
            routePolicy={a: x["routePolicy"] for a, x in data.items()},
        )

    errors = []
    rows = []
    for i, (job, values) in enumerate(zip(jobs, prior, strict=True)):
        a, b = (combine(result[j]) for j in [i, i + len(jobs)])
        delta = max(abs(x - y) for x, y in zip(values, a["mean"]))
        if delta > 1e-8:
            errors.append((i, delta))
        rows.append(
            [
                job,
                values,
                a["mean"][: len(values)],
                b["mean"],
                a["policy"],
                b["policy"],
                b["costs"],
                b["routePolicy"],
            ]
        )
    return dict(
        task=task, n=spec["samples"], program=program, input=sig, rows=rows, errors=errors, shares=shares
    )


def worker(entry):
    task, out, reuse = entry
    path = out / (digest(task)[:24] + ".gz")
    if path.is_file():
        rec = json.loads(gzip.decompress(path.read_bytes()))
        if rec["task"] != list(task):
            raise ValueError(task)
        if not rec["errors"]:
            return "cached", None
    try:
        rec = run(task, reuse)
        atomic_bytes(path, gzip.compress(packed(rec).encode(), compresslevel=2, mtime=0))
        if rec["errors"]:
            return "drift", (task, rec["errors"][:2])
        return "ok", None
    except Exception:
        error = traceback.format_exc()
        write_json(path.with_suffix(".error"), dict(task=task, error=error))
        return "failed", (task, error[-300:])


def main():
    from collections import Counter
    from .replay import _compute_allowed

    _compute_allowed()
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument(
        "--reuse", type=Path, help="Recheck program, world, jobs, shares and signed baseline before reuse"
    )
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--kind", choices=["day", "field", "all"], default="all")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    todo = [q for q in tasks() if a.kind == "all" or q[-1] == a.kind]
    if a.test:
        todo = [
            q
            for q in todo
            if q[0] in (1, 6, 14, 18)
            and not q[3]
            and (
                q[2]
                in (
                    REF,
                    FIXED,
                    "Fighter",
                    "Wizard",
                    "Druid",
                    "Ranger",
                    "Rogue",
                    "Monk",
                    "Paladin",
                    "Warlock",
                    "Artificer",
                    "Artificer/Battle Smith/EFA",
                    "base:Expert Sidekick/TCE",
                    "base:Gunslinger/ValdaGunslinger",
                    "base:Tamer/HelianasGuidetoMonsterHunting",
                    RANGED,
                )
            )
        ]
    meta = dict(
        parent=PARENT,
        manifest=sha(BASE / "release.json"),
        files={
            n: sha(Path(__file__).with_name(n))
            for n in ("route_runtime.mjs", "route_revision.py", "route_trials.py", "named_loadout.py")
        },
        tasks=todo,
    )
    plan = a.out / "plan.json"
    if plan.exists() and json.loads(plan.read_bytes()) != json.loads(packed(meta)):
        raise ValueError("different inputs")
    write_json(plan, meta)
    print("total", len(todo), flush=True)
    start = time.time()
    ct = Counter()
    with ProcessPoolExecutor(a.workers, initializer=init) as pool:
        for i, (status, why) in enumerate(pool.map(worker, ((q, a.out, a.reuse) for q in todo)), 1):
            ct[status] += 1
            if why and ct[status] < 6:
                print(status, why, flush=True)
            if not i % 300 or i == len(todo):
                print(i, dict(ct), round(time.time() - start, 1), flush=True)
    if ct["drift"] or ct["failed"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
