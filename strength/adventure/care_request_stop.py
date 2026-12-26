"""Isolate the decision to continue after a drop in H3 from the healing effect."""

import gzip
import json
import sys
from collections import Counter
from pathlib import Path

from strength.adventure import mouth_runs as parent
from strength.adventure.chain_catalog import require
from strength.adventure.convoy_edition import change
from strength.adventure.ritual_trials import load
from strength.adventure.validation import digest, verify_bundle
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import care_request_proof as proof


def options(data):
    # Screen only for an actual fall before entry. HP loss is resolved
    # by Actor.hit at runtime, never inferred by subtracting the die.
    out = {}
    for key in ("same", "here"):
        x = data[key]
        falls = {
            t["who"]
            for t in x["trace"]
            if t["type"] == "shaft" and t["direction"] == "up" and t["damage"]
        }
        if falls:
            out["six-" + key] = key
        gift = proof.event(x["trace"], "care-dose")
        if gift and gift["id"] in falls:
            out["shadow-here"] = key
    return out


def edited(parentDir, root):
    verify_bundle(parentDir, parentDir.name)
    tool = parent.base.cap.old.road.old
    files = tool.opened(parentDir)
    change(
        files,
        parent.base.BOOK,
        [
            (
                "      climbs.set(p.key,p.attempt);",
                """      climbs.set(p.key,p.attempt);
      const savedHP=actor(p.who).hp,savedTemp=actor(p.who).temp;""",
            ),
            (
                "      record('shaft',p);",
                """      if(p.damage)record('fall-account',{id:p.who,direction:p.direction,before:savedHP,temp:savedTemp,raw:p.damage,
           amount:p.paidFall?0:p.damage,after:actor(p.who).hp,left:actor(p.who).temp,feather:!!p.paidFall});
      record('shaft',p);""",
            ),
            (
                "          if(a.hp<=3)return 'shaft-open';",
                """          const prior=assistance.spent;
          const gain=prior?.kind==='here'&&prior.id===id?prior.healed:0;
          const limit=deal.care.cut==='shadow'?3+gain:6;
          record('review-climb',{id,hp:a.hp,limit,gain,roll:e.die,attempt:e.attempt});
          if(a.hp<=limit)return 'shaft-open';""",
            ),
        ],
    )
    (root / "programs").mkdir(parents=True, exist_ok=True)
    return tool.seal(root / "programs", files)


def packets(home, root):
    header = load(home, "checked")
    index = {(t["leaf"], t["trial"]): t["stamp"] for t in header["records"]}
    folders = {}
    for v in header["cases"]:
        leaf, code = v["leaf"], v["program"]
        file = home / "results" / code / (leaf + ".gz")
        data = json.loads(gzip.decompress(file.read_bytes()))
        require(
            all(digest(data[c]) == index[leaf, c] for c in ("same", "here")),
            "different prior trace",
        )
        if code not in folders:
            folders[code] = edited(home / "programs" / code, root)
        folder = folders[code]
        yield v, folder, data, root / "results" / folder.name / (leaf + ".gz")


def run(home, root, n):
    require(not root.resolve().is_relative_to(ROOT) and 1 <= n <= 16, "external")
    jobs = []
    total = Counter()
    for c, folder, d, file in packets(home, root):
        how = options(d)
        total.update(how.keys())
        if not how or file.exists():
            continue
        file.parent.mkdir(parents=True, exist_ok=True)
        plans = {
            a: d[b]["q"]["care"] | {"cut": a.split("-")[0]} for a, b in how.items()
        }
        args = {
            "q": {k: v for k, v in d["same"]["q"].items() if k != "care"},
            "arms": plans,
            "file": str(file),
        }
        cmd = [
            *parent.base.cap.runner.source.stone_days.NODE,
            str(folder / parent.base.cap.runner.source.HARNESS),
            str(folder),
            "event",
            json.dumps([args]),
        ]
        jobs.append(Job(c["leaf"], cmd, timeout=420, env={"UV_THREADPOOL_SIZE": "1"}))
    print(len(jobs), total, flush=True)
    for v in run_jobs(jobs, n):
        require(
            not v.error
            and not v.timed_out
            and not v.exitcode
            and not v.stdout_truncated,
            v.key + v.stderr.decode(errors="replace")[:950],
        )
    print("finished", flush=True)


def verify_stop(v, old, test, origin, k):
    q = test["q"]
    require(
        q == old["q"] | {"care": old["q"]["care"] | {"cut": k.split("-")[0]}},
        "different plan",
    )

    def filtered(log):
        return [e for e in log if e["type"] not in ("review-climb", "fall-account")]

    log = test["trace"]
    bills = proof.many(log, "fall-account")
    require(bills, "missing fall")
    for b in bills:
        left = max(0, b["temp"] - b["amount"])
        require(
            b["left"] == left
            and b["after"] == max(0, b["before"] - max(0, b["amount"] - b["temp"])),
            "false HP loss",
        )
    checks = proof.many(log, "review-climb")
    for z in checks:
        require(
            z["limit"] == (6 if k.startswith("six") else 3 + z["gain"]),
            "wrong decision",
        )
    pivot = next((u for u in checks if u["hp"] <= u["limit"]), None)
    changed = bool(pivot and pivot["hp"] > 3)
    until = filtered(log[: log.index(pivot)]) if changed else filtered(log)
    require(
        until == old["trace"][: len(until)] and test["custody"] == old["custody"],
        "changed prefix",
    )
    if changed:
        require(
            test["turnLedger"] == old["turnLedger"][: len(test["turnLedger"])]
            and not proof.many(log, "breach")
            and not proof.many(log, "contact"),
            "forced fight",
        )
    else:
        require(
            filtered(log) == old["trace"]
            and all(test[m] == old[m] for m in old if m not in ("trace", "q")),
            "unearned intervention",
        )
    expected = proof.state(test)
    matched = pivot or {}
    point = {
        "time": matched.get("time", ""),
        "hp": matched.get("hp", ""),
        "limit": matched.get("limit", ""),
        "gain": matched.get("gain", ""),
        "who": matched.get("id", ""),
        "changed": int(changed),
        "buffered": sum(b["temp"] > 0 for b in bills),
        "history": json.dumps(bills, sort_keys=True, separators=(",", ":")),
        "started": int(bool(proof.event(old["trace"], "contact"))),
        "original": old["parley"],
        "end": test["parley"],
    }
    return (
        {j: v[j] for j in ("level", "grid", "seed", "leaf", "side", "face")}
        | point
        | {
            "trial": k,
            "parent": origin,
            "returned": int(test["legs"][-1]["to"] == "village"),
            "stamp": digest(test),
            "prefix": digest(until),
        }
        | expected
    )


def reconcile(home, root, partial=False):
    rows = []
    for v, folder, d, f in packets(home, root):
        activated = options(d)
        if not activated:
            continue
        if partial and not f.exists():
            continue
        raw = json.loads(gzip.decompress(f.read_bytes()))
        require(raw.keys() == activated.keys(), "different trigger")
        for arm, src in activated.items():
            try:
                row = verify_stop(v, d[src], raw[arm], src, arm)
            except Exception as err:
                raise ValueError((arm, v["leaf"])) from err
            rows.append(row | {"version": folder.name})
    require(partial or len(rows) == 1460, "incomplete fall test")
    return rows


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
