"""Test appointment times on the same initiative streams. The timing is fixed before entry."""

import argparse
import json
from collections import defaultdict
from pathlib import Path

from strength.physical_workers import Job, run_jobs

from . import aftermath_scores, exit_report
from . import passage_audit as audit
from . import passage_evidence as bank
from . import passage_matched as paired
from . import passage_score as score
from . import passage_trials as run
from .decision_trials import table
from .field_profiles import require
from .live_pilot import ROOT, sha, write
from .validation import digest, encode, verify_bundle

DELAYS = (1, 2)


def script():
    source, tail = (
        run.observer(True).decode().split("for (const { where, probes, ...q }")
    )
    require("writeFileSync(where" in tail, "changed observer")
    for old, new in [
        (
            "function run(q, order, lastAttempt)",
            "function run(q, order, lastAttempt, first)",
        ),
        (
            "const decision = lastAttempt === undefined ?",
            """const decision = t.round < first && here.room==='13' && !carry ? 'wait' : lastAttempt === undefined ?""",
        ),
        (
            "passage(order, t.round,",
            'passage(lastAttempt===3 ? "hold" : order, t.round,',
        ),
        ("case 'carry':", "case 'wait':break;\n      case 'carry':"),
    ]:
        require(source.count(old) == 1, "changed decision")
        source = source.replace(old, new)
    return (source + """
for (const { where, ...q } of JSON.parse(jobs)) {
  const result = [1,2].map(first=>{
    const main=run(q,'joint',undefined,first);
    const points=main.points.filter(p=>p.mask==='111'&&p.post);
    const stopped=points.some(p=>p.post.stopped);
    const probe=stopped || points.some(p=>p.t===3) ? run(q,'joint',stopped?null:3,first) : null;
    const wait = points.some(p=>p.t===3 && p.post.stopped) ? run(q,'hold',undefined,first) : null;
    return {main,probe,wait};
  });
  writeFileSync(where,gzipSync(JSON.stringify({input:q,result,edition:folder.split('/').at(-1),rankEligible:false})),{flag:'wx'});
}
""").encode()


def files():
    return {
        **{n: b for n, b in run.scripts(True).items() if n.endswith("_orders.mjs")},
        "timing.mjs": script(),
    }


def contract():
    return {
        "programmes": paired.contract(),
        "files": {k: sha(v) for k, v in files().items()},
        "delays": list(DELAYS),
        "rankEligible": False,
    }


def receipt(q, item):
    require(
        item["input"] == q
        and item["edition"] == bank.version(q, "with")
        and len(item["result"]) == len(DELAYS)
        and item["rankEligible"] is False,
        "unexpected timing input",
    )
    return digest(item)


def register(work, workers):
    execute(work, workers, contract(), files(), list(paired.inputs()), receipt)


def execute(work, workers, label, scripts, batch, validate):
    require(not work.is_relative_to(ROOT), "use an external directory")
    work.mkdir(mode=0o700, parents=True, exist_ok=True)
    run.keep(work / "run.json", encode(label))
    for n, data in scripts.items():
        run.keep(work / n, data)
    bundles = {
        k: paired.build(run.child.apply(p), "with")
        for k, p in run.trials.materialize(work).items()
    }
    pins = []
    for i in range(0, len(batch), 48):
        jobs = []
        parts = []
        for q in batch[i : i + 48]:
            folder = bundles[run.trials.address(q)]
            require(folder.name == bank.version(q, "with"), "wrong role")
            k = digest(q)
            path = work / (k + ".json.gz")
            tmp = work / (k + ".part")
            parts.append((q, path, tmp))
            if not path.exists() and not tmp.exists():
                jobs.append(
                    Job(
                        k,
                        [
                            "node",
                            "--v8-pool-size=1",
                            str(work / "timing.mjs"),
                            str(folder),
                            json.dumps([{**q, "where": str(tmp)}]),
                        ],
                        timeout=120,
                        env={"UV_THREADPOOL_SIZE": "1"},
                    )
                )
        if jobs:
            for r in run_jobs(jobs, workers):
                require(
                    r.exitcode == 0 and not r.error and not r.timed_out,
                    "timing failure " + r.stderr.decode(errors="replace")[-820:],
                )
        for q, path, tmp in parts:
            item = run.trials.previous.load(path if path.exists() else tmp)
            pins.append(validate(q, item))
            if not path.exists():
                tmp.replace(path)
        print("verified", len(pins), flush=True)
    for folder in bundles.values():
        verify_bundle(folder, folder.name)
    run.keep(work / "complete.json", encode({"header": digest(label), "runs": pins}))


PUBLIC = ROOT / "docs/work-notes/adventure-policy-evidence/timing-20261215"


def raw(root):
    info = json.loads((root / "complete.json").read_bytes())
    require(
        info["header"] == digest(contract())
        and (root / "run.json").read_bytes() == encode(contract())
        and all((root / k).read_bytes() == v for k, v in files().items()),
        "different clock experiment",
    )
    for v in bank.VERSIONS.values():
        verify_bundle(root / "bases/workshop_exit" / v["with"], v["with"])
    for q, seal in zip(paired.inputs(), info["runs"], strict=True):
        item = run.trials.previous.load(root / (digest(q) + ".json.gz"))
        require(receipt(q, item) == seal, "changed clock record")
        yield item


def restore(root):
    read = bank.reader(root)
    lines = (root / "index.jsonl").read_bytes().splitlines()
    for q, s in zip(paired.inputs(), lines, strict=True):
        k, paths = json.loads(s)
        require(k == digest(q), "changed appointment")
        results = [
            {
                "main": read(i),
                "probe": read(j) if j is not None else None,
                "wait": read(k) if k is not None else None,
            }
            for i, j, k in paths
        ]
        yield {
            "input": q,
            "result": results,
            "edition": bank.version(q, "with"),
            "rankEligible": False,
        }


def check(q, delay, main, probe, wait):
    payment = run.anchor("joint", main)
    need_wait = bool(payment and payment["t"] == 3 and payment["post"]["stopped"])
    require(need_wait == (wait is not None), "missing or extra wait")
    for b in (main, probe, wait):
        if not b:
            continue
        r = b["observation"]
        audit.vessel(q, "with", r)
        require(
            all(row[0] >= delay or row[3] != "dispel-pillar" for row in r["orders"]),
            "moved the clock",
        )
        for p in b["points"]:
            if p["t"] < delay:
                require(
                    p["decision"] == ("carry" if p["carry"] else "wait"),
                    "ignored commitment",
                )
        require(
            not any(x[3] == "dagger-body" and x[0] >= 3 for x in r["orders"]),
            "changed remote schedule",
        )
    audit.check_scope(q, "joint", main, probe)
    branches = {"joint": main, "conserve": main, "hold": wait}
    if wait:
        score.same_state("joint", main, wait)
    award = score.evaluate(q, "joint", branches, probe)
    r = main["observation"]
    _, s, life = aftermath_scores.observation(q, r)
    eligible = bool(award.proof or s["onTime"])
    both = eligible and s["disabled"]
    return [
        int(s["disabled"]),
        int(s["mageStopped"]),
        int(s["onTime"]),
        int(eligible),
        int(both),
        int(both and s["mageStopped"]),
        int(s["partySafe"]),
        s["dead"],
        sum(x[1] in score.audit.field.NAMES for x in r["paid"]),
        float(award.actual),
        float(award.verified),
        *life["survival"],
    ]


KEYS = ("cohort", "layout", "care", "seat", "waitRounds")
METRICS = (
    "stop",
    "mage",
    "crossed",
    "eligible",
    "joint",
    "triple",
    "safe",
    "deaths",
    "payments",
    "physical",
    "verified",
    "survivalLow",
    "survivalHigh",
)


def immediate(root):
    for q, pair in bank.restore(root):
        if "with" not in pair:
            continue
        x = pair["with"]
        main = x["main"]["joint"]
        p = run.anchor("joint", main)
        wait = x["main"]["hold"] if p and p["t"] == 3 and p["post"]["stopped"] else None
        yield q, main, wait, x["result"].get(run.select(x["main"])[1].get("joint"))


def render(items, source):
    group = defaultdict(list)
    net = defaultdict(list)
    cases = [[*KEYS, "seed", *METRICS]]
    store = bank.Writer()
    seals = []
    matches = {}
    for item, (q, now, previous, walk) in zip(items, immediate(source), strict=True):
        seals.append(receipt(q, item))
        paths = []
        for n, case in enumerate(
            [{"main": now, "probe": walk, "wait": previous}] + item["result"]
        ):
            main = case["main"]
            probe = case["probe"]
            wait = case["wait"]
            require(
                main["observation"]["begin"] == now["observation"]["begin"],
                "different starting party",
            )
            if n:
                paths.append(
                    [
                        store.save(main),
                        store.save(probe) if probe else None,
                        store.save(wait) if wait else None,
                    ]
                )
            row = check(q, n, main, probe, wait)
            key = (
                q["cohort"],
                q["layout"],
                q["plan"],
                "Ref" if q["control"] else "Cleric",
                n,
            )
            cases.append([*key, q["seed"], *row])
            group[key].append(row)
            parent = (*key[:3], n)
            if q["control"]:
                old = matches.pop((*parent, q["seed"]))
                net[parent].append(
                    [
                        old[9] - row[9],
                        old[10] - row[10],
                        old[11] - row[12],
                        old[12] - row[11],
                    ]
                )
            else:
                matches[*parent, q["seed"]] = row
        store.index.append(encode([digest(q), paths]))
    require(not matches and len(seals) == 800, "incomplete appointment pairs")
    groups = [[*KEYS, "runs", *METRICS]]
    for k, v in sorted(group.items()):
        groups.append(
            [
                *k,
                len(v),
                *[sum(row[i] for row in v) for i in range(9)],
                *exit_report.mean([u[9:] for u in v]),
            ]
        )
    pairs = [
        [
            "cohort",
            "layout",
            "care",
            "waitRounds",
            "pairs",
            "physicalNet",
            "verifiedNet",
            "survivalLow",
            "survivalHigh",
        ]
    ]
    for k, v in sorted(net.items()):
        pairs.append([*k, len(v), *exit_report.mean(v)])
    data = {
        **store.files(),
        "inputs.json": encode(contract()),
        "cases.csv": table(cases),
        "groups.csv": table(groups),
        "net.csv": table(pairs),
    }
    data["summary.json"] = encode(
        {
            "rankEligible": False,
            "appointments": len(cases) - 1,
            "receipts": digest(seals),
            "caller": sha(Path(__file__).read_bytes()),
            "parent": sha((source / "summary.json").read_bytes()),
            "files": {k: sha(v) for k, v in data.items()},
        }
    )
    return data


def verify(where=PUBLIC):
    data = render(restore(where), bank.PUBLIC)
    require(
        set(data) == {p.name for p in where.iterdir()}
        and all((where / k).read_bytes() == b for k, b in data.items()),
        "timing evidence changed",
    )
    return json.loads(data["summary.json"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--run", type=Path)
    parser.add_argument(
        "--generate", type=Path, nargs=3, metavar=("RAW", "PARENT", "REPORT")
    )
    args = parser.parse_args()
    if args.run:
        register(args.run.resolve(), args.workers)
    elif args.generate:
        area, source, out = args.generate
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT),
            "fresh external report required",
        )
        data = render(raw(area), source)
        for k, b in data.items():
            write(out / k, b)
        print(json.loads(data["summary.json"])["appointments"])
    else:
        print(verify()["appointments"])
