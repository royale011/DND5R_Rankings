"""Replay only changed encounters, pairing the two programs on identical characters and seeds."""

from __future__ import annotations
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from functools import lru_cache
from contextlib import closing
from copy import deepcopy
import argparse, gzip, hashlib, json, sqlite3, time, traceback
from .core import REF, FIXED, packed, tier, sha, LINKED
from .store import FunctionStore
from .kernel import materialize
from .replay import packet, options, envelope, execute
from .rules import BANNERS
from .scene_revision import VERSION
from strength.storage import PUBLIC, write_json, atomic_bytes

PARENT = "v2.41.4-strength-90de897ca7fe0abc"
BASE = PUBLIC / "local" / PARENT


def digest(x):
    return hashlib.sha256(packed(x).encode()).hexdigest()


def init():
    global f
    f = FunctionStore(BASE)
    f.scene_revision = True
    f.prepared = lru_cache(3000)(
        lambda k, l, w, s, *, cohort: tuple(FunctionStore.prepared(f, k, l, w, s, cohort=cohort))
    )
    f.env_names = {i: k for k, i in f.envs.items()}


def tasks():
    with FunctionStore(BASE) as store:
        for lv in [18, 14, 17, 19, 20, 11, 12, 13, 15, 16]:
            sql = (
                "select distinct cohort,actor,env from field where lv=? and job=10 and branch=1 and mode=0"
                if lv < 17
                else "select distinct cohort,actor,env from day where lv=? and di=18 and env=0 and mode=0"
            )
            for co, actor, env in store.shards[tier(lv)].execute(sql, (lv,)):
                key = store._auditor_names[actor]
                if lv >= 17 and not (
                    key in (REF, FIXED) or "Artificer" in key and not key.startswith("Wizard/")
                ):
                    continue
                yield (lv, co, key, env, "")
        with closing(
            sqlite3.connect((BASE / "function-builds.sqlite3").resolve().as_uri() + "?mode=ro", uri=True)
        ) as db:
            for k, v, lv in db.execute("select identity,variant,level from build where level>=11"):
                if lv <= 16 or "奇械师" in k:
                    yield (lv, 1, k, 0, v)


def paid_arms(store, key, lv, spec):
    """Decompose the saved draw into the original two independently seeded arms."""
    import ast
    from .core import PUB

    tree = ast.parse((PUB / "official_paid_choices.py").read_text("utf8"))
    shares = next(
        a.value
        for a in tree.body
        if isinstance(a, ast.Assign) and any(getattr(t, "id", "") == "SHARES" for t in a.targets)
    )
    rates = {k.value: v.left.value / v.right.value for k, v in zip(shares.keys, shares.values, strict=True)}
    fraction = rates[store.names[key]["class_name"]]
    _, paid = packet(
        store,
        key + "@paid-drops",
        lv,
        "standard",
        "mixed",
        options(envelope({})),
        task="field.7.0",
        cohort=0,
        samples=2048,
        screen=128,
        trace_samples=0,
    )
    index = {packed(p): i for i, p in enumerate(spec["profiles"])}
    draws = spec["families"]["candidate"]
    base = deepcopy(draws)
    extra = deepcopy(draws)
    for w in (0, 1):
        for stock in range(4):
            combined = {tuple(ids): m for ids, m in draws[w][stock]}
            alt = {
                tuple(index[packed(paid["profiles"][i])] for i in ids): m
                for ids, m in paid["families"]["candidate"][w][stock]
            }
            initial = [(ids, (m - fraction * alt.get(ids, 0)) / (1 - fraction)) for ids, m in combined.items()]
            if (
                min(x for _, x in initial) < -1e-10
                or abs(sum(x for _, x in initial) - 1) > 1e-9
                or abs(sum(alt.values()) - 1) > 1e-9
            ):
                raise ValueError(("invalid paid split", key, lv, w, stock))
            base[w][stock] = [[list(ids), v] for ids, v in initial if v > 1e-12]
            extra[w][stock] = [[list(ids), v] for ids, v in alt.items()]
    spec["families"].update(base=base, paid=extra)
    spec["identities"].update(base=key, paid=key)
    return {"base": 1 - fraction, "paid": fraction}


def measure(task, prior_file=None):
    lv, co, key, en, variant = task
    env = f.env_names[en]
    day = lv >= 17
    n = 512 if co else 2048
    mode = 2
    role = "candidate"
    if variant:
        from .named_scenes import request, program_for

        source, spec, _ = request(f, key, variant, lv, n)
        label = program_for(source)
        from .named_results import ManuscriptReader

        with ManuscriptReader(BASE, key, variant) as b:
            ds, fs, _ = b._data(1, b.alias, lv, "standard", 0)
    else:
        ds, fs, _ = f._data(co, key, lv, env, mode)
        opt = options(envelope({}))
        if key.startswith("Warlord/") and key.removesuffix(LINKED).endswith("/KT-CLL"):
            opt["flags"] = opt["before_flags"] = set(BANNERS)
        who = key
        if key == FIXED:
            who = REF
            role = "bard"
        if key == REF:
            role = "reference"
        label, spec = packet(
            f,
            who,
            lv,
            env,
            "mixed",
            opt,
            task="day.18" if day else "field.10.1",
            samples=n,
            screen=48 if co else 160 if day else 128,
            trace_samples=0,
            cohort=co,
        )
    jobs = []
    expect = []
    if day:
        for team in (0, 1):
            for rep, seed in enumerate((870251, 431887 if co else 1208749)):
                row = ds[18, team, rep]
                jobs.append(
                    dict(
                        kind="day",
                        days=[18],
                        task=18,
                        team=("mixed", "bard")[team],
                        seed=seed,
                        train=913991 if co and rep else 290117,
                        policies=[0, 1, 2, 3],
                    )
                )
                expect.append(
                    [
                        row[x]
                        for x in ("success", "combat", "civil", "primary_rate", "secondary_rate", "both_rate")
                    ]
                )
    else:
        for job, branch in ((7, 0), (8, 1), (10, 1)):
            if job == 8 and not ("Artificer" in key or "奇械师" in key or key in (REF, FIXED)):
                continue
            row = fs[job, branch, 0]
            for rep, seed in enumerate((1512201, 8804107)):
                jobs.append(
                    dict(
                        kind="field",
                        task=job,
                        branch=branch,
                        locked=False,
                        seed=seed,
                        train=492713,
                        policies=[0],
                    )
                )
                expect.append([row["ab"[rep]]])
    shares = (
        paid_arms(f, key, lv, spec) if co == 0 and not day and key + "@paid-drops" in f.names else {role: 1.0}
    )
    spec.update(
        seats=list(shares), jobs=[dict(job, sceneRevision=flag) for flag in (False, True) for job in jobs]
    )
    program = materialize(f, label).name
    fingerprint = digest(spec)
    if prior_file and prior_file.is_file():
        prev = json.loads(gzip.decompress(prior_file.read_bytes()))
        if (
            prev["program"] == program
            and prev["input"] == fingerprint
            and prev["task"] == list(task)
            and [x[1] for x in prev["rows"]] == expect
            and not prev["errors"]
        ):
            return prev
    result = execute(f, (label, spec))

    def combined(item):
        values = item["seats"]
        if len(shares) == 1:
            return values[role]
        return {
            "mean": [sum(weight * values[k]["mean"][0] for k, weight in shares.items())],
            "costs": {
                label: sum(weight * values[k]["costs"].get(label, 0) for k, weight in shares.items())
                for label in sorted({s for k in shares for s in values[k]["costs"]})
            },
            "policy": {k: values[k]["policy"] for k in shares},
        }

    cuts = []
    errors = []
    for i, (job, prior) in enumerate(zip(jobs, expect, strict=True)):
        before, after = [combined(result[ix]) for ix in (i, i + len(jobs))]
        delta = max(abs(a - b) for a, b in zip(prior, before["mean"]))
        if delta > 1e-8:
            errors.append([i, delta])
        cuts.append(
            [
                job,
                prior,
                before["mean"][: len(prior)],
                after["mean"][:8],
                before["policy"],
                after["policy"],
                after["costs"],
            ]
        )
    record = dict(task=task, version=VERSION, n=n, program=program, input=fingerprint, rows=cuts, errors=errors)
    if len(shares) > 1:
        record.update(shares=shares, arms=[r["seats"] for r in result])
    return record


def work(args):
    task, out, reuse = args
    name = digest(task)[:24]
    dest = out / (name + ".json.gz")
    if dest.exists():
        prev = json.loads(gzip.decompress(dest.read_bytes()))
        if prev["task"] != list(task) or prev["version"] != VERSION:
            raise ValueError(task)
        return ("cached", None)
    try:
        record = measure(task, reuse / dest.name if reuse else None)
        atomic_bytes(dest, gzip.compress(packed(record).encode(), mtime=0))
        return ("drift", task) if record["errors"] else ("ok", None)
    except Exception:
        why = traceback.format_exc()[-2500:]
        write_json(out / (name + ".error"), dict(task=task, error=why))
        return ("failed", (task, why[-170:]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dest", type=Path)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument(
        "--reuse",
        type=Path,
        help="Prior run. Only exact input, program and matched comparator records can be reused.",
    )
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--subset", choices=["days", "fields", "all"], default="all")
    args = ap.parse_args()
    from .replay import _compute_allowed

    _compute_allowed()
    out = args.dest
    out.mkdir(parents=True, exist_ok=True)
    batch = list(tasks())
    if args.subset != "all":
        batch = [q for q in batch if (q[0] >= 17) == (args.subset == "days")]
    if args.test:
        batch = [
            q
            for q in batch
            if q[0] in (14, 18)
            and not q[3]
            and (
                q[2]
                in (
                    "Artificer",
                    "Artificer/Battle Smith/EFA",
                    REF,
                    FIXED,
                    "Wizard",
                    "Artificer/Forge Adept/ExploringEberron24",
                )
                or "制图师" in q[2]
            )
        ]
    ticket = {
        "parent": PARENT,
        "manifest": sha(BASE / "release.json"),
        "module": sha(Path(__file__).with_name("scene_revision.py")),
        "program": sha(Path(__file__)),
        "tasks": batch,
    }
    plan = out / "plan.json"
    if plan.exists() and json.loads(plan.read_bytes()) != json.loads(packed(ticket)):
        raise ValueError("use an empty output for changed inputs")
    write_json(plan, ticket)
    from collections import Counter

    counts = Counter()
    start = time.time()
    print("tickets", len(batch), flush=True)
    with ProcessPoolExecutor(args.workers, initializer=init) as pool:
        for i, (status, err) in enumerate(pool.map(work, ((q, out, args.reuse) for q in batch)), 1):
            counts[status] += 1
            if err and counts[status] < 5:
                print(status, err, flush=True)
            if i % 100 == 0 or i == len(batch):
                print(i, dict(counts), round(time.time() - start, 1), flush=True)
    if counts["failed"] or counts["drift"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
