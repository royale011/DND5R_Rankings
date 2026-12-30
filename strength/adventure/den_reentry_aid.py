"""Follow a stabilised climber only when the live crossing ended unresolved.
Replay from departure; verify identical history through the rescue opportunity.
"""

import gzip
import json
import sys
from collections import defaultdict
from pathlib import Path

from strength.adventure import mouth_runs as base
from strength.adventure.chain_catalog import require
from strength.adventure.convoy_edition import change
from strength.adventure.ritual_trials import load
from strength.adventure.validation import digest, verify_bundle
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import den_reentry_runs as runs
from . import den_reentry_short as short

PATCH = """        if(!goWest()){
          const previous=structuredClone(trip.west);
          record('west-delay',{group:body(),stock,at:s.now});
          const rescue=linkWest();
          if(rescue==='pending')return end('repeat-west-open');
          need(foot()&&linkPlan?.rejoined&&previous.debris,'unproved crossing');
          record('west-care',{rescue,group:body(),stock,at:s.now,cover:linkPlan});
          if(rescue==='withdraw'){
            return end(retire()?'patient-home':'patient-unresolved');
          }
          if(!spellLight())return end('west-dark');
          deal.forkLight=lightOwner();
          if(!goWest())return end('assisted-west-open');
        }"""


def expand(folder, parent):
    tool = base.base.cap.old.road.old
    verify_bundle(parent, parent.name)
    files = tool.opened(parent)
    change(
        files,
        base.base.BOOK,
        [("        if(!goWest())return end('repeat-west-open');", PATCH)],
    )
    (folder / "programs").mkdir(parents=True, exist_ok=True)
    return tool.seal(folder / "programs", files)


def selections(home, stage, target):
    data = load(home / stage, "checked")
    keys = defaultdict(dict)
    for t in data["records"]:
        if t["end"] != "repeat-west-open":
            continue
        keys[t["leaf"], t["mode"]][t["trial"] + "-" + str(t["copy"])] = t["stamp"]
    for c in data["cases"]:
        k, m = c["leaf"], c["mode"]
        if (k, m) not in keys:
            continue
        folder = home / stage / "programs" / c["program"]
        root = expand(target, folder)
        f = home / stage / "results" / folder.name
        raw = json.loads(
            gzip.decompress(
                ((f / m if stage == "official" else f) / (k + ".gz")).read_bytes()
            )
        )
        affected = {a: raw[a] for a in keys[k, m]}
        require(
            all(digest(t) == keys[k, m][a] for a, t in affected.items()),
            "missing preceding route",
        )
        dest = target / "results" / root.name / m / (k + ".gz")
        yield c, root, affected, dest


def exercise(home, target):
    require(not target.resolve().is_relative_to(ROOT), "external only")
    jobs = []
    for stage in ("official", "short"):
        for c, folder, original, dest in selections(home, stage, target):
            if dest.exists():
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            q = {
                k: v
                for k, v in next(iter(original.values()))["q"].items()
                if k != "fork"
            }
            args = {
                "q": q,
                "arms": {k: t["q"]["fork"] for k, t in original.items()},
                "file": str(dest),
            }
            cmd = [
                *base.base.cap.runner.source.stone_days.NODE,
                str(folder / base.base.cap.runner.source.HARNESS),
                str(folder),
                "event",
                json.dumps([args]),
            ]
            jobs.append(
                Job(
                    c["leaf"] + c["mode"],
                    cmd,
                    timeout=300,
                    env={"UV_THREADPOOL_SIZE": "1"},
                )
            )
    for v in run_jobs(jobs, 5):
        require(
            not v.error
            and not v.timed_out
            and not v.exitcode
            and not v.stdout_truncated,
            str(v.key) + v.stderr.decode(errors="replace")[:1200],
        )
    print(len(jobs), flush=True)


def finish(seed, home, target, stage, packet):
    """Replace only the continuation after a previously unresolved H4.
    No extra face, daylight, rest, player or reward.
    """
    from strength.adventure import grid_policy as grids
    from strength.adventure import return_verify

    from . import den_reentry_proof as proof

    expected = sum(t["end"] == "repeat-west-open" for t in packet["records"])

    def key(r):
        return r["leaf"], r["mode"], r["trial"], int(r["copy"])

    updates = {key(r): r for r in packet["records"]}
    traces = {key(r): r for r in packet["timeline"]}
    rescue = []
    geometry = {g: {} for g in grids.MODES}
    activations = {
        (r["leaf"], r["mode"]): r
        for r in (
            short.cohort()
            if stage == "short"
            else [v for v, _, _ in runs.original(seed)]
        )
    }
    for c, folder, prior, path in selections(home, stage, target):
        fresh = json.loads(gzip.decompress(path.read_bytes()))
        require(fresh.keys() == prior.keys(), "missing assistance control")
        tiles = {
            s: set(map(tuple, m))
            for s, m in json.loads(
                (folder / "adventure/ambush-binding.json").read_bytes()
            )["floor"].items()
        }
        v = activations[c["leaf"], c["mode"]]
        parent = next((seed / "results" / v["group"]).glob("*/" + v["leaf"] + ".gz"))
        first = json.loads(gzip.decompress(parent.read_bytes()))[c["mode"]]
        require(digest(first) == v["archive"], "different first expedition")
        for arm, x in fresh.items():
            old = prior[arm]
            g = x["q"]["grid"]
            log = x["trace"]
            a = proof.event(log, "west-delay")
            b = proof.event(log, "west-care")
            require(
                a
                and b
                and a["time"] == old["cut"]
                and log[: log.index(a)] == old["trace"][:-1]
                and x["cost"][: len(old["cost"])] == old["cost"]
                and x["turnLedger"][: len(old["turnLedger"])] == old["turnLedger"]
                and x["q"] == old["q"]
                and x["legs"][: len(old["legs"])] == old["legs"],
                "changed decision before recovery",
            )
            again = b["rescue"] == "retry"
            require(
                x["westHistory"][-1] == old["west"]
                if again
                else x["west"] == old["west"],
                "different crossing",
            )
            require(
                b["time"] == b["cover"]["rejoined"]
                and a["stock"] == b["stock"]
                and x["rest"] == old["rest"]
                and not old["west"].get("pending")
                and not old["west"]["remainingSnake"],
                "unsecured treatment or unearned refresh",
            )
            tag = arm.split("-")[0]
            z, start, tail = proof.summary(v, first, x, x["q"]["fork"], tag)
            k = key(z)
            previous = updates[k]
            require(
                previous["end"] == "repeat-west-open"
                and previous["stamp"] == digest(old),
                "duplicate or wrong continuation",
            )
            fault = ""
            try:
                return_verify.carry(g, b["cover"])
                proof.physical(g, k, (v, x, tail, tiles))
            except grids.RangeConflict as e:
                fault = str(e)
            label = c["level"], c["side"], c["seed"], c["mode"], arm
            geometry[g][label] = fault
            updates[k] = z
            events = json.dumps(
                proof.snapshot(first, x, start, tail),
                ensure_ascii=False,
                separators=(",", ":"),
                sort_keys=True,
            )
            if k in traces:
                traces[k]["events"] = events
            rescue.append(
                {
                    "leaf": c["leaf"],
                    "mode": c["mode"],
                    "arm": arm,
                    "program": folder.name,
                    "previous": previous["stamp"],
                    "current": z["stamp"],
                    "before": previous["life"],
                    "after": z["life"],
                    "outcome": z["end"],
                    "events": events,
                }
            )
    require(len(rescue) == expected, "incomplete follow-up")
    keys = sorted(set().union(*(d.keys() for d in geometry.values())))
    measure = grids.choose(
        {g: {k: geometry[g].get(k, "") for k in keys} for g in grids.MODES},
        lambda g, k, v: grids.consistent(not v, v),
    )
    return packet | {
        "records": list(updates.values()),
        "timeline": list(traces.values()),
        "care": rescue,
        "careGrid": measure,
    }


if __name__ == "__main__":
    exercise(Path(sys.argv[1]), Path(sys.argv[2]))
