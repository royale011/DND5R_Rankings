"""In B6, follow the first actual defensive exception through its next six seconds."""

import gzip
import json
import os
import subprocess
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import slot_evidence as tests
from . import slot_trials as runner
from .chain_catalog import require
from .validation import digest, verify_bundle

HERE = Path(__file__).parent
ARMS = ("protect", "press")
MEASURE = (
    "kill",
    "attack",
    "harm",
    "allyHit",
    "burst",
    "allyBurst",
    "hurt",
    "down",
    "actorDown",
    "actorHurt",
)


def script():
    old = runner.driver().decode().split("// One immutable case")[0]
    before = "  result.selection="
    require(old.count(before) == 1, "stale capture")
    return (
        old.replace(
            before,
            "  result.pulse=c.labels.map(mark=>inContact(audit,actors,mark));\n"
            + before,
        )
        + (HERE / "slot_pulse.js.inc").read_text()
    ).encode()


def selection(entry):
    jobs = defaultdict(list)
    matches = []

    def add(p, mark):
        actual = entry["reuse"].get(p, p)
        if mark not in jobs[actual]:
            jobs[actual].append(mark)
        return actual, jobs[actual].index(mark)

    stable = entry["rows"][entry["reuse"].get("two", "two")]
    for plan in ARMS:
        for i, v in enumerate(stable["budget"]["choices"]):
            if tests.action(tests.reason(plan, v)) == v["spell"]:
                continue
            counterpart = entry["rows"][entry["reuse"].get(plan, plan)]
            proposed = counterpart["budget"]["choices"][i]
            keep = lambda d: {
                k: z for k, z in d.items() if k not in ("reason", "spell")
            }
            require(
                v["spell"] == "Ray of Frost"
                and proposed["spell"] == "Magic Missile"
                and keep(v) == keep(proposed),
                "not a paired opportunity",
            )
            mark = {k: v[k] for k in ("at", "target")}
            matches.append((plan, v, add("two", mark), add(plan, mark)))
            break
    requests = [
        {"plan": k, "tape": entry["rows"][k]["tape"], "labels": g}
        for k, g in jobs.items()
    ]
    return requests, matches


def cases(root):
    for q in runner.queries("1B"):
        if q["key"] != "regular":
            continue
        obs = runner.readout(runner.workpath(root, "1B", False), q)
        asks, groups = selection(obs)
        if asks:
            yield q, asks, groups, obs


def launch(root, n, limit):
    require(
        not root.resolve().is_relative_to(runner.ROOT.resolve()) and 1 <= n <= 16,
        "external only",
    )
    w = root / "pulse"
    w.mkdir(exist_ok=True)
    fn = w / "watch.mjs"
    if not fn.exists():
        fn.write_bytes(script())
    require(script() == fn.read_bytes(), "stale observer")
    jobs = []
    codes = set()
    for q, asks, _, obs in cases(root):
        codes.add(obs["edition"])
        path = w / (digest(q) + ".gz")
        if not path.exists():
            jobs.append({"where": str(path) + ".raw", "q": q, "jobs": asks})
    if limit:
        jobs = jobs[:limit]
    require(len(codes) == 1, "mixed versions")
    code = codes.pop()
    base = root / "engines/1B" / code
    verify_bundle(base, code)

    def batch(chunk):
        resp = subprocess.run(
            ["node", "--v8-pool-size=1", str(fn), str(base), "1B", json.dumps(chunk)],
            check=False,
            capture_output=True,
            timeout=180,
            env=os.environ | {"DRAW_CHECK": "clean", "DRAW_RULE": "separate"},
        )
        if resp.returncode:
            raise ValueError((chunk[0]["q"], resp.stderr.decode()[:1400]))
        for req in chunk:
            p = Path(req["where"])
            p.rename(p.with_suffix(""))

    print("pulse", len(jobs), flush=True)
    with ThreadPoolExecutor(max_workers=n) as pool:
        for k, _ in enumerate(
            pool.map(batch, [jobs[i : i + 5] for i in range(0, len(jobs), 5)])
        ):
            if k % 20 == 0:
                print("verified", min(len(jobs), (k + 1) * 5), flush=True)
    print("matched", flush=True)


def check(root):
    w = root / "pulse"
    require(script() == (w / "watch.mjs").read_bytes(), "unverified observation")
    for q, asks, groups, e in cases(root):
        blob = json.loads(gzip.decompress((w / (digest(q) + ".gz")).read_bytes()))
        require(
            q == blob["q"] and [v[0] for v in blob["out"]] == [t["plan"] for t in asks],
            "changed questions",
        )
        packets = dict(blob["out"])
        for plan, obs, base, act in groups:
            first, last = (packets[k][i] for k, i in (base, act))
            require(
                first["prefix"] == last["prefix"]
                and first["spell"] == "Ray of Frost"
                and last["spell"] == "Magic Missile"
                and all(first[k] == last[k] == obs[k] for k in ("at", "target")),
                "changed turn",
            )
            yield dict(
                seed=q["seed"],
                block=q["block"],
                policy=q["policy"],
                geometry=q["geometry"],
                armor=int(q["armor"]),
                plan=plan,
                target=obs["target"],
                kind=obs["kind"],
                stage=obs["stage"],
                at=obs["at"],
                first=obs["first"],
                bloodied=int(obs["bloodied"]),
                prefix=first["prefix"],
                **{
                    p + "_" + k: v[k]
                    for p, v in (("ray", first), ("missile", last))
                    for k in MEASURE
                },
            )


if __name__ == "__main__":
    launch(Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]))
