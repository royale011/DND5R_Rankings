"""Stress tests after an identical expense. Never pool the rerolls into a passage award."""

import argparse
import json
from hashlib import sha256
from pathlib import Path

from strength.physical_workers import Job, run_jobs

from . import aftermath_edition as edition
from . import passage_audit as audit
from . import passage_evidence as evidence
from . import passage_score as score
from . import passage_trials as run
from .cove_eye_edition import install
from .decision_trials import table
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha
from .validation import digest, encode, verify_bundle

SAMPLES = 64
# Prior examples A, B and two boundary cases selected in the sequential run.
CASES = {
    "A": (22146125, "apart", "care", "hold", "plain"),
    "B": (24430127, "near", "care", "insist", "plain"),
    "C": (24932440, "near", "care", "base", "vessel"),
    "D": (25864126, "near", "mass", "hold", "vessel"),
}


def case(label):
    seed, layout, plan, name, arm = CASES[label]
    (q,) = [
        q
        for q in run.trials.requests()
        if (q["seed"], q["layout"], q["plan"], q["control"])
        == (seed, layout, plan, False)
    ]
    return q, name, arm


def bind(folder, arm):
    if arm == "vessel":
        folder = run.child.apply(folder)
    files = edition.files(folder)
    old = (
        "new Set(lockedPassages),shellStartFeet"
        + (",options.seed??1" if arm == "vessel" else "")
        + ")"
    )
    call = (
        "function continuation(c,order,index,locked,shellStartFeet"
        + (",seed" if arm == "vessel" else "")
        + ")"
    )
    install(
        files,
        "workshop_exit.mjs",
        [
            (old, old[:-1] + ",options.monitor)"),
            (call, call[:-1] + ",monitor)"),
            (
                "function prepareTurn(){",
                "function prepareTurn(){\n    monitor.enter(c.dice,round,owner());",
            ),
        ],
    )
    return edition.seal(folder.parent, files)


def observer():
    code, tail = run.observer(True).decode().split("for (const { where, probes, ...q }")
    require("writeFileSync(where" in tail, "changed runner")
    for a, b in [
        (
            "function run(q, order, lastAttempt)",
            "function run(q, order, lastAttempt, monitor)",
        ),
        ("    seed: q.seed,", "    seed: q.seed, monitor,"),
        (
            "      return stopped;",
            "      monitor.trigger(proof);\n      return stopped;",
        ),
    ]:
        require(code.count(a) == 1, "wrong intervention")
        code = code.replace(a, b)
    return (code + """
import {future} from './passage_futures.mjs';
for (const {q,name,cut,samples,where} of JSON.parse(jobs)) {
  function play(walk, sample, recorded) {
    const meter=future(q.seed,cut,sample,recorded);
    const branch=run(q,name,walk?null:undefined,meter);
    const tape=meter.close();
    return {branch,tape};
  }
  const base=play(false,null);
  const shared=play(true,null);
  const fixed=play(true,0,base.tape);
  const fresh=samples.map(i=>[play(false,i),play(true,i)]);
  writeFileSync(where,gzipSync(JSON.stringify({q,name,cut,samples,base,shared,fixed,fresh,edition:folder.split('/').at(-1)})),{flag:'wx'});
}
""").encode()


def items(root):
    for label in CASES:
        q, name, arm = case(label)
        batch = run.trials.previous.load(
            root / arm / "episodes" / (digest(q) + ".json.gz")
        )
        if arm == "vessel":
            primary = batch["main"]
        else:
            parent = next(x for x in run.openings() if x["input"] == q)
            primary = parent["result"]
        require(
            batch["edition"] == evidence.version(q, arm) and batch["input"] == q,
            "wrong history",
        )
        p = run.anchor(name, primary[name])
        require(p["post"]["stopped"], "expected successful action")
        alt = batch["result"][run.select(primary)[1][name]]
        yield label, q, name, arm, primary[name], alt, p


def scripts():
    return {
        **{n: b for n, b in run.scripts(True).items() if n.endswith("_orders.mjs")},
        "future.mjs": observer(),
        "passage_futures.mjs": (HERE / "passage_futures.mjs").read_bytes(),
    }


def register(root, workers):
    require(not root.is_relative_to(ROOT), "outside repository required")
    work = root / "futures"
    work.mkdir(exist_ok=True)
    for n, b in scripts().items():
        run.keep(work / n, b)
    labels = {}
    groups = run.trials.materialize(work)
    jobs = []
    for label, q, name, arm, main, alt, p in items(root):
        folder = bind(groups[run.trials.address(q)], arm)
        cut = {k: p[k] for k in ("n", "t", "id")}
        labels[label] = [folder.name, cut, digest(main), digest(alt)]
        for i in range(0, SAMPLES, 8):
            token = f"{label}-{i}"
            where = work / (token + ".json.gz")
            if where.exists():
                continue
            params = [
                {
                    "q": q,
                    "name": name,
                    "cut": cut,
                    "samples": list(range(i + 1, i + 9)),
                    "where": str(where),
                }
            ]
            jobs.append(
                Job(
                    token,
                    [
                        "node",
                        "--v8-pool-size=1",
                        str(work / "future.mjs"),
                        str(folder),
                        json.dumps(params),
                    ],
                    timeout=180,
                    env={"UV_THREADPOOL_SIZE": "1"},
                )
            )
    run.keep(
        work / "index.json",
        encode({"spec": labels, "inputs": {n: sha(b) for n, b in scripts().items()}}),
    )
    if jobs:
        for r in run_jobs(jobs, workers):
            require(
                r.exitcode == 0 and not r.error and not r.timed_out,
                "future replay failed " + r.stderr.decode(errors="replace")[-1010:],
            )
    return labels


def raw(root):
    work = root / "futures"
    header = json.loads((work / "index.json").read_bytes())
    for n, b in scripts().items():
        require((work / n).read_bytes() == b, "changed diagnostic code")
    for label in CASES:
        q, name, _arm = case(label)
        v, cut, _, _ = header["spec"][label]
        verify_bundle(work / "bases/workshop_exit" / v, v)
        base = None
        for i in range(0, SAMPLES, 8):
            batch = run.trials.previous.load(work / f"{label}-{i}.json.gz")
            require(
                batch["q"] == q
                and batch["name"] == name
                and batch["edition"] == v
                and batch["cut"] == cut
                and batch["samples"] == list(range(i + 1, i + 9)),
                "changed diagnostic",
            )
            frozen = [batch[k] for k in ("base", "shared", "fixed")]
            if base is None:
                yield label, header["spec"][label], frozen
                base = frozen
            else:
                require(frozen == base, "different reference future")
            yield from (
                (label, j, pair)
                for j, pair in zip(batch["samples"], batch["fresh"], strict=True)
            )
    require(
        header["inputs"] == {n: sha(b) for n, b in scripts().items()},
        "unbound diagnostic",
    )


def restore(where):
    reader = evidence.reader(where)
    for line in (where / "futures.jsonl").read_bytes().splitlines():
        label, spec, paths = json.loads(line)
        yield label, spec, [{"branch": reader(i), "tape": tape} for i, tape in paths]


def validate_draws(sample, seed, d, reference=None):
    for key, value in d.items():
        require(0 <= value < 1, "random draw outside range")
        if sample is None:
            continue
        data = f"4D/next/{seed}/{sample}/{key}".encode()
        expected = int.from_bytes(sha256(data).digest()[:4], "little") / 2**32
        require(value == (reference or {}).get(key, expected), "different draw")


def outcome(q, arm, name, main, walk):
    score.same_state(name, main, walk)
    point = run.anchor(name, main)
    score.verify_order(name, point, walk, True)
    result = []
    for branch in (main, walk):
        facts = score.inspect(q, branch)
        o = branch["observation"]
        audit.vessel(q, arm, o)
        require(
            not any(e.get("extra") and e["round"] >= point["t"] for e in o["events"]),
            "extra dice after cut need a new sample",
        )
        result.extend(
            [
                int(facts["retreat"]),
                int(facts["mage"]),
                sum(z[3] for z in o["end"]),
                sum(
                    e["type"] == "opportunity-attack" and e["round"] >= point["t"]
                    for e in o["events"]
                ),
            ]
        )
    return result


def report(archive, selected, items0):
    entries = iter(items0)
    trace = []
    rows = [
        [
            "case",
            "seed",
            "continuation",
            "mainCrossed",
            "mainMage",
            "mainDeaths",
            "mainReactions",
            "walkCrossed",
            "walkMage",
            "walkDeaths",
            "walkReactions",
        ]
    ]

    def take(label):
        key, spec, paths = next(entries)
        require(key == label, "misplaced example")
        trace.append(
            encode(
                [label, spec, [[archive.save(x["branch"]), x["tape"]] for x in paths]]
            )
        )
        return spec, paths

    for label in CASES:
        q, name, arm = case(label)
        x = selected[label][arm]
        old = x["main"][name]
        alt = x["result"][run.select(x["main"])[1][name]]
        p = run.anchor(name, old)
        spec, (actual, shared, fixed) = take(label)
        require(
            spec[1:] == [{k: p[k] for k in ("n", "t", "id")}, digest(old), digest(alt)]
            and len(spec[0]) == 64,
            "different preselected state",
        )
        for original, rep in ((old, actual), (alt, shared)):
            a = original["observation"]
            b = rep["branch"]["observation"]
            # Adding the referee recorder creates a new manifest and tape ID.
            # Every substantive field must reproduce the original.
            require({**b, "tape": a["tape"]} == a, "original observation drift")
            validate_draws(None, q["seed"], rep["tape"])
        primary = actual["branch"]
        validate_draws(0, q["seed"], fixed["tape"], actual["tape"])
        for kind, w in (("shared", shared), ("byTurn", fixed)):
            rows.append(
                [label, q["seed"], kind, *outcome(q, arm, name, primary, w["branch"])]
            )
        for sample in range(1, SAMPLES + 1):
            j, (left, right) = take(label)
            require(j == sample, "missing future")
            for u in (left, right):
                score.same_state(name, primary, u["branch"])
                validate_draws(sample, q["seed"], u["tape"])
            rows.append(
                [
                    label,
                    q["seed"],
                    sample,
                    *outcome(q, arm, name, left["branch"], right["branch"]),
                ]
            )
    require(next(entries, None) is None, "extra future")
    return {"futures.jsonl": b"\n".join(trace) + b"\n", "futures.csv": table(rows)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("work", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    register(args.work.resolve(), args.workers)
