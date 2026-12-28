"""Time actual progressive confirmations, including extra launches and promotion overhead."""

import json
import lzma
import sys
import time
from pathlib import Path

import budget_score as score
import fixed
import paired
import play_budget as base
from milestones import replace

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.contracts import tier
from strength.physical_workers import Job, run_jobs
from strength.storage import checksum


def executable(home, temp):
    file = base.code(home, temp)
    text = file.read_text()
    a = text.index("const started=performance.now(),scores=[];")
    b = text.index("const compare=performance.now()", a)
    selection = text[a:b]
    selection = replace(
        selection, "let policy=scores[0][1],best=", "policy=scores[0][1];let best="
    )
    original = "const started=performance.now(),scores=[];"
    resume = """
    let policy;
    if(spec.resume){
        const v=spec.resume;
        if(spec.seed!==v.seed||spec.task!==v.task||spec.team!==v.team||!spec.policies.includes(v.policy))throw Error('wrong state');
        policy=v.policy;
        if(v.route!==null){
            [world.crewPolicy,world.rite,world.extraFocus]=v.route;
            world.tryRestraint=true;
        }
    }else{
    """
    text = text[:a] + selection.replace(original, original + resume) + "}\n" + text[b:]
    text = replace(
        text,
        "for(let i=0;i<spec.samples;i++){",
        "for(let i=spec.startAt;i<spec.startAt+spec.samples;i++){",
    )
    file.write_text(text)
    return file


def decide(series, n, mode):
    rec = series.sample(n)
    if mode == "quarter":
        return n == 512
    if mode == "exact":
        return n == 2048
    if mode in ("repeat", "risk"):
        return series.repeated(n)["stable"]
    require(mode == "guard", "unknown method")
    return rec["stable"] and rec["sameGrade"]


def measure(
    paths, model, calibrations, anchorFile, target, mode, workers, *, pool=None
):
    started = time.perf_counter()
    require(
        target.resolve().is_relative_to(Path("/tmp"))
        and not target.exists()
        and 1 <= workers <= 16,
        "new isolated run",
    )
    target.mkdir(parents=True)
    anchors = base.data(anchorFile)
    require(
        anchors["rankEligible"] is False
        and all(q[0] not in range(20) for q in anchors["rows"]),
        "future observations in control set",
    )
    common = score.raw_index(anchors)
    profiles = {}
    jobs = {}
    held = {}
    data = {}
    signatures = {}
    for i, arm, path in base.anchors(paths, [model.code]):
        source = paired.read(path)
        require(source["name"] == model.name and source["who"] == i, "person")
        home, q = fixed.kit(paths[arm], source, "after")
        if home not in profiles:
            profiles[home] = executable(home, target / "programs")
            if pool is not None:
                from hot import resident

                profiles[home] = resident(profiles[home])
        ix = i, source["lv"], arm
        jobs[ix] = (profiles[home], q)
        data[ix] = [[] for _ in range(20)]
        held[ix] = [None] * 20
        signatures[ix] = checksum(path)
    ready = time.perf_counter()
    live = set(score.LEVELS)
    stages = []
    final = {}
    prior = 0
    extra = []
    promoted = {}
    for n in {
        "exact": [2048],
        "quarter": [512],
        "guard": score.BORDER["start"],
        "repeat": score.BORDER["start"][1:],
        "risk": score.BORDER["start"][1:],
    }[mode]:
        if not live:
            break
        begin = time.perf_counter()
        requests = []
        tasks = {}
        for ix, (runner, q) in sorted(jobs.items(), key=lambda v: -v[0][1]):
            i, lv, arm = ix
            if tier(lv) not in live:
                continue
            destination = target / f"{lv}-{arm}.json"
            payload = [
                dict(v, resume=prev, startAt=prior, samples=n - prior)
                for v, prev in zip(q["jobs"], held[ix], strict=True)
            ]
            if not prior or pool is None:
                destination.write_bytes(encode({**q, "jobs": payload}))
            code = destination.stem
            tasks[code] = ix, payload
            requests.append(
                Job(
                    code,
                    ["node", "--v8-pool-size=1", str(runner), str(destination)],
                    timeout=600,
                    env={"UV_THREADPOOL_SIZE": "1"},
                )
            )
        screen = 0.0
        confirm = 0.0
        responses = (
            run_jobs(requests, workers)
            if pool is None
            else pool.advance(requests, prior, n)
        )
        for job in responses:
            if job.error or job.exitcode or job.timed_out or job.stdout_truncated:
                raise RuntimeError(
                    (job.key, job.stderr.decode(errors="replace")[-470:])
                )
            ix, payload = tasks[job.key]
            for j, (request, response) in enumerate(
                zip(payload, json.loads(job.stdout), strict=True)
            ):
                obs = response["seats"]["candidate"]
                blocks = obs["blocks"]
                require(
                    (
                        response["screen"],
                        response["training_seed"],
                        response["seed"],
                        response["samples"],
                    )
                    == (160, request["train"], request["seed"], n - prior),
                    "wrong inputs",
                )
                require(
                    len(data[ix][j]) * 64 == prior
                    and len(blocks) * 64 == n - prior
                    and abs(sum(blocks) / (60000 * (n - prior)) - obs["mean"][0])
                    < 1.0e-9,
                    "missing prefix",
                )
                saved = {
                    "policy": obs["policy"],
                    "route": obs.get("routePolicy"),
                    "seed": request["seed"],
                    "task": request["task"],
                    "team": request["team"],
                }
                require(
                    held[ix][j] == saved if prior else held[ix][j] is None,
                    "unreproducible rehearsal",
                )
                held[ix][j] = saved
                data[ix][j].extend(blocks)
                screen += obs["ms"][0] / 1000
                confirm += obs["ms"][1] / 1000
        needs = {}
        for t in sorted(live):
            series = score.Series(
                model,
                t,
                calibrations[t],
                {l: score.one_wave(model, l, data, common) for l in score.LEVELS[t]},
            )
            if decide(series, n, mode):
                live.remove(t)
                final[t] = series.sample(n)
                if mode == "risk" and n < 2048:
                    from certify import watch

                    flags = watch(series, n)
                    for (lv, k), must in zip(series.pairs[0], flags, strict=True):
                        if must:
                            needs.setdefault(lv, []).extend([k, k + 1])
        if needs:
            picked = [q for q in requests if tasks[q.key][0][1] in needs]
            masks = {q.key: needs[tasks[q.key][0][1]] for q in picked}
            require(
                pool is not None and len(set(needs) & set(promoted)) == 0,
                "invalid promotion",
            )
            promoted.update(needs)
            for r in pool.advance(picked, n, 2048, masks):
                ix, payload = tasks[r.key]
                for j, answer in zip(masks[r.key], json.loads(r.stdout), strict=True):
                    v = answer["seats"]["candidate"]
                    values = v["blocks"]
                    require(
                        answer["seed"] == held[ix][j]["seed"]
                        and v["policy"] == held[ix][j]["policy"]
                        and v.get("routePolicy") == held[ix][j]["route"]
                        and len(values) * 64 == 2048 - n,
                        "truncated extension",
                    )
                    require(
                        abs(sum(values) / 60000 / (2048 - n) - v["mean"][0]) < 1.0e-9,
                        "extension changed the payoff",
                    )
                    data[ix][j].extend(values)
                    confirm += v["ms"][1] / 1000
            extra.append([n, len(picked), sum(map(len, masks.values())) * (2048 - n)])
        stages.append([n, len(requests), time.perf_counter() - begin, screen, confirm])
        prior = n
    if pool is not None:
        pool.close()
    require(not live and len(final) == 4, "no full fallback")
    rows = [[i, l, a, signatures[i, l, a], v] for (i, l, a), v in sorted(data.items())]
    outcome = {
        "version": base.STAMP,
        "rankEligible": False,
        "rows": rows,
        "policy": mode,
    }
    (target / "blocks.xz").write_bytes(lzma.compress(encode(outcome), preset=1))
    require(base.data(target / "blocks.xz") == outcome, "results changed on readback")
    elapsed = time.perf_counter() - started
    return {
        "identity": model.name,
        "policy": mode,
        "wall": elapsed,
        "setup": ready - started,
        "stages": stages,
        "draws": sum(len(v) * 64 for k in data.values() for v in k),
        "jobs": sum(v[1] for v in stages),
        "extra": extra,
        "promoted": {str(k): v for k, v in promoted.items()},
        "receipt": digest(rows),
        "levels": [final[t]["n"] for t in range(1, 5)],
        "rankEligible": False,
    }


def check(run, model, calibrations, bank, output):
    values = base.data(output / "blocks.xz")
    require(digest(values["rows"]) == run["receipt"], "changed result file")
    for i, lv, arm, source, channels in values["rows"]:
        length = run["levels"][tier(lv) - 1] // 64
        expected = bank[i, lv, arm]
        promoted = run.get("promoted", {}).get(str(lv), [])
        require(
            [r if j in promoted else r[:length] for j, r in enumerate(expected)]
            == channels,
            "a resume shifted an opening or a choice",
        )
    approved = score.world([model], calibrations, bank)
    policy = run["policy"]
    if policy == "risk":
        from certify import watch

        policy = "repeat"
        need = {}
        for t in range(1, 5):
            s = approved[model.code, t]
            flags = watch(s, s.stop(policy)["n"])
            for (lv, k), flag in zip(s.pairs[0], flags, strict=True):
                if flag:
                    need.setdefault(str(lv), []).extend([k, k + 1])
        require(run["promoted"] == need, "unjustified extension")
    lengths = [approved[model.code, t].stop(policy)["n"] for t in range(1, 5)]
    require(lengths == run["levels"], "later outcomes leaked into a decision")
    (output / "receipt.json").write_bytes(encode(run))


def study(bench, plans, calibrations, bank, root, design, folder, hot=False):
    anchor = bench / (folder.name + "-precomputed.xz")
    rows = [[i, lv, a, digest(v), v] for (i, lv, a), v in bank.items() if i >= 97]
    anchor.write_bytes(lzma.compress(encode({"rows": rows, "rankEligible": False})))
    timeline = []
    for i in design:
        model = next(v for v in plans if v.code == i)
        methods = ["exact", "quarter", "guard"]
        methods = methods[i % 3 :] + methods[: i % 3]
        if hot:
            methods.reverse()
            methods.append("repeat")
        for method in methods:
            target = bench / (("hot-" if hot else "run-") + f"{i}-{method}")
            if (target / "receipt.json").is_file():
                record = json.loads((target / "receipt.json").read_bytes())
                require(
                    record["policy"] == method and record["identity"] == model.name,
                    "stale timing",
                )
            elif hot:
                from hot import Pool

                pool = Pool(16)
                try:
                    record = measure(
                        root, model, calibrations, anchor, target, method, 16, pool=pool
                    )
                except BaseException:
                    pool.close()
                    raise
            else:
                record = measure(root, model, calibrations, anchor, target, method, 16)
            check(record, model, calibrations, bank, target)
            print(i, method, round(record["wall"], 3), record["levels"], flush=True)
            timeline.append(record)
    (folder / ("resident.json" if hot else "actual.json")).write_bytes(encode(timeline))


if __name__ == "__main__":
    work, cards, account, folder = map(Path, sys.argv[1:5])
    plans, curves = score.basis(account)
    body = score.raw_index(base.data(work / "full/blocks.xz"))
    study(
        work,
        plans,
        curves,
        body,
        base.public(cards),
        [3, 6, 7, 11],
        folder,
        hot=sys.argv[5:] == ["hot"],
    )
