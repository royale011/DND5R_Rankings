"""A whole-party continuation at the first silenced pillar, or the scheduled last attempt."""

import argparse
import json
from pathlib import Path

from strength.physical_workers import Job, run_jobs

from . import exit_evidence as parent
from . import exit_trials as trials
from . import passage_edition as child
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

LAST = dict(zip(trials.NAMES, (1, 2, 2, 3, 3, 4, 3, 3), strict=True))
ORIGINAL = "b46289273d79a65431f350954aaabf4fb670e177430e7c645bc9d2119a5d1f2b"


def observer(rogue):
    # Keep the previous runner and every historical program fingerprint intact.
    src = trials.SCRIPT.read_text(encoding="utf-8")
    changes = [
        (
            "import { route, stoppedHere, orders as protocols } from './exit_orders.mjs';",
            "import { stoppedHere } from './exit_orders.mjs';\nimport { passage } from './passage_orders.mjs';",
        ),
        ("function run(q, order) {", "function run(q, order, lastAttempt) {"),
        (
            "route(order, t.round, id, here.room, pillars, !!carry, !!spell)",
            "passage(order, t.round, id, here, !!carry, !!spell, lastAttempt)",
        ),
        ("for (const { where, ...q }", "for (const { where, probes, ...q }"),
        (
            "for (const name of protocols) result[name] = run(q, name);",
            "for (const [key, order, last] of probes) result[key] = run(q, order, last);",
        ),
    ]
    for old, new in changes:
        require(src.count(old) == 1, "changed observation point")
        src = src.replace(old, new)
    if rogue:
        src = src.replace(
            "import { stoppedHere }", "import { route, orders, stoppedHere }"
        )
        src = src.replace(
            "const decision = passage(",
            "const decision = lastAttempt === undefined ? route(order, t.round, id, here.room, pillars, !!carry, !!spell) : passage(",
        )
        src = src.replace(
            "  const result = {};",
            """  const main = {}, result = {};
  const prior = new Set();
  for (const name of orders) main[name] = run(q, name);
  for (const name of orders) {
    const casts = main[name].points.filter(p => p.mask === '111' && p.post);
    const first = casts.find(p => p.post.stopped);
    const last = first ? null : probes[name];
    const point = first ?? casts.find(p=>p.t === last);
    if(!point) continue;
    const key = digest([point.post.checksum,name==='early',last]);
    if(!prior.has(key)) result[key]=run(q,name,last);
    prior.add(key);
  }""",
        )
        src = src.replace(
            "for (const [key, order, last] of probes) result[key] = run(q, order, last);",
            "",
        )
        src = src.replace("    input: q,", "    main, input: q,")
    return src.encode()


def anchor(name, b):
    points = [p for p in b["points"] if p["mask"] == "111" and "post" in p]
    first = next((p for p in points if p["post"]["stopped"]), None)
    require(
        bool(first) == b["observation"]["objective"]["disabled"],
        "unrecorded first success",
    )
    if first:
        return first
    return next((p for p in points if p["t"] == LAST[name]), None)


def select(branches):
    """Group only identical post-action states with the same remaining orders in 11c."""
    chosen = {}
    refs = {}
    for name in trials.NAMES:
        p = anchor(name, branches[name])
        if not p:
            continue
        final = None if p["post"]["stopped"] else LAST[name]
        key = digest([p["post"]["checksum"], name == "early", final])
        chosen.setdefault(key, [key, name, final])
        refs[name] = key
    return list(chosen.values()), refs


def openings():
    versions = trials.programs()
    seals = []
    for q, item in zip(trials.requests(), parent.restore(), strict=True):
        seals.append(trials.validate_job(q, item, versions[trials.address(q)]))
        yield item
    require(digest(seals) == ORIGINAL, "changed parent results")


def schedule(rogue=False):
    if rogue:
        return [(q, LAST) for q in trials.requests()]
    return [(item["input"], select(item["result"])[0]) for item in openings()]


def scripts(rogue):
    return {
        "passage_replay.mjs": observer(rogue),
        **{
            n: (HERE / n).read_bytes()
            for n in ("passage_orders.mjs", "exit_orders.mjs")
        },
    }


def contract(batch, rogue):
    return {
        "rankEligible": False,
        "parent": ORIGINAL,
        "rogue": rogue,
        "feature": child.feature() if rogue else None,
        "added": (
            {
                n: sha((HERE / n).read_bytes())
                for n in ("passage_rogue.mjs", "passage_edition.py")
            }
            if rogue
            else {}
        ),
        "caller": sha(Path(__file__).read_bytes()),
        "request": digest(batch),
        "programs": trials.contract(),
        "files": {n: sha(v) for n, v in scripts(rogue).items()},
    }


def validate(q, probes, item, version):
    if isinstance(probes, dict):
        require(
            probes == LAST and tuple(item["main"]) == trials.NAMES,
            "missing original plans",
        )
        probes = select(item["main"])[0]
    else:
        require("main" not in item, "replaced prior")
    require(
        item["input"] == q
        and item["edition"] == version
        and item["rankEligible"] is False
        and list(item["result"]) == [k for k, _, _ in probes],
        "wrong continuation",
    )
    return digest(item)


def keep(path, data):
    if not path.exists():
        write(path, data)
    require(path.read_bytes() == data, "reused directory has different files")


def run(root, workers, rogue):
    require(not root.is_relative_to(ROOT), "use an external directory")
    root.mkdir(parents=True, exist_ok=True)
    batch = schedule(rogue)
    label = contract(batch, rogue)
    keep(root / "index.json", encode(label))
    for n, b in scripts(rogue).items():
        keep(root / n, b)
    bundles = trials.materialize(root)
    if rogue:
        bundles = {k: child.apply(v) for k, v in bundles.items()}
    keep(
        root / "editions.json",
        encode([[*k, v.name] for k, v in sorted(bundles.items())]),
    )
    rows = root / "episodes"
    rows.mkdir(exist_ok=True)
    pins = []
    print(len(batch), sum(len(p) for q, p in batch), digest(label), flush=True)
    for i in range(0, len(batch), 64):
        todo = []
        waiting = []
        for q, probes in batch[i : i + 64]:
            k = digest(q)
            path = rows / (k + ".json.gz")
            tmp = rows / (k + ".part")
            folder = bundles[trials.address(q)]
            waiting.append((q, probes, path, tmp, folder.name))
            if not path.exists() and not tmp.exists():
                argv = [{**q, "probes": probes, "where": str(tmp)}]
                todo.append(
                    Job(
                        k,
                        [
                            "node",
                            "--v8-pool-size=1",
                            str(root / "passage_replay.mjs"),
                            str(folder),
                            json.dumps(argv),
                        ],
                        timeout=120,
                        env={"UV_THREADPOOL_SIZE": "1"},
                    )
                )
        if todo:
            for r in run_jobs(todo, workers):
                require(
                    r.exitcode == 0
                    and not r.error
                    and not r.timed_out
                    and not r.stdout_truncated,
                    "replay failed "
                    + r.key
                    + " "
                    + r.stderr.decode(errors="replace")[-1300:],
                )
        for q, probes, path, tmp, version in waiting:
            data = trials.previous.load(path if path.exists() else tmp)
            pins.append(validate(q, probes, data, version))
            if not path.exists():
                tmp.replace(path)
        print("matched", len(pins), flush=True)
    for folder in bundles.values():
        verify_bundle(folder, folder.name)
    keep(root / "complete.json", encode({"index": digest(label), "runs": pins}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("work", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--rogue", action="store_true")
    args = parser.parse_args()
    run(args.work.resolve(), args.workers, args.rogue)
