"""Hold a reaction only for a still-visible caster the mage has already tried to interrupt."""

import argparse
import json
from pathlib import Path

from strength.physical_workers import Job, run_jobs

from . import aftermath_edition as edition
from . import table_trials as t
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import ROOT, sha
from .validation import digest, encode, verify_bundle

PLANS = ("respond", "hold")


def inputs():
    for q in t.inputs():
        if q["cohort"].startswith("test") and q["layout"] == "near":
            yield q


def reserve(bundle):
    body = edition.files(bundle)
    install(
        body,
        "workshop_exit.mjs",
        [
            (
                "function counter(pending,rank){",
                """const interrupted=new Map();
  function counter(pending,rank){""",
            ),
            (
                "return {counterAction:actionId,rank,save:response,",
                """interrupted.set(pending.q.actorId,{when:round,spell:pending.id});
    return {counterAction:actionId,rank,save:response,""",
            ),
            (
                "distance(MAGE,id)<=(w.spirit==='shell'?10:5))return MAGE;",
                """distance(MAGE,id)<=(w.spirit==='shell'?10:5)){
      // No lookahead. The caster may move or may have no further spells.
      const witness=visible(MAGE).find(peer=>peer!==id && able(peer) &&
        distance(MAGE,peer)<=rule('Counterspell').range.distance.amount &&
        interrupted.has(peer) && interrupted.get(peer).when>=round-1);
      if(!witness||!ranks('Counterspell','reaction').length)return MAGE;
      logAt('reaction-kept',{id,witness,...interrupted.get(witness),room:at(id)});
    }""",
            ),
        ],
    )
    return edition.seal(bundle.parent, body)


def header():
    return {
        "rankEligible": False,
        "inputs": digest(list(inputs())),
        "scripts": {n: sha(v) for n, v in t.edition.scripts().items()},
        "plans": [t.briefing(n) for n in PLANS],
        "program": sha(Path(__file__).read_bytes()),
    }


def validate(item, q, version):
    require(
        item["input"] == q
        and item["edition"] == version
        and item["rankEligible"] is False
        and len(item["result"]) == len(PLANS),
        "changed reserve case",
    )
    return digest(item)


def run(work, workers):
    require(not work.is_relative_to(ROOT), "external directory required")
    dest = work / "reserve"
    dest.mkdir(parents=True, exist_ok=True)
    h = header()
    t.draws.keep(dest / "plan.json", encode(h))
    for n, data in t.edition.scripts().items():
        t.draws.keep(dest / n, data)
    teams = {k: reserve(v) for k, v in t.edition.build(work / "bases").items()}
    versions = [teams[c].name for c in (False, True)]
    t.draws.keep(dest / "versions.json", encode(versions))
    seals = []
    batch = list(inputs())
    print(len(batch), digest(h), flush=True)
    for i in range(0, len(batch), 32):
        jobs = []
        parts = []
        for q in batch[i : i + 32]:
            folder = teams[q["control"]]
            k = digest(q)
            path = dest / (k + ".json.gz")
            tmp = dest / (k + ".part")
            parts.append((q, folder, path, tmp))
            if path.exists() or tmp.exists():
                continue
            payload = [{**q, "briefings": h["plans"], "where": str(tmp)}]
            jobs.append(
                Job(
                    k,
                    [
                        "node",
                        "--v8-pool-size=1",
                        str(dest / "table.mjs"),
                        str(folder),
                        json.dumps(payload),
                    ],
                    timeout=150,
                    env={"UV_THREADPOOL_SIZE": "1"},
                )
            )
        if jobs:
            for r in run_jobs(jobs, workers):
                require(
                    r.exitcode == 0 and not r.error and not r.timed_out,
                    r.key + " " + r.stderr.decode(errors="replace")[-680:],
                )
        for q, folder, path, tmp in parts:
            item = t.draws.old.load(path if path.exists() else tmp)
            seals.append(validate(item, q, folder.name))
            if not path.exists():
                tmp.replace(path)
        print("checked", len(seals), flush=True)
    for folder in teams.values():
        verify_bundle(folder, folder.name)
    t.draws.keep(dest / "complete.json", encode({"header": digest(h), "seals": seals}))


if __name__ == "__main__":
    arg = argparse.ArgumentParser()
    arg.add_argument("work", type=Path)
    arg.add_argument("--workers", type=int, default=1)
    args = arg.parse_args()
    run(args.work.resolve(), args.workers)
