"""Reproducible turn-by-turn comparisons. Scenarios are not weighted alternatives."""

import json
import sys
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import formation_cases as cases
from .chain_catalog import require
from .validation import digest, encode

CODE = Path(__file__).with_name("formation_check.mjs")
ROWS = {"1E": 16, "3A": 4, "3E": 16}


def inputs(site):
    for p, offset in (("A", 27122301), ("B", 28122301)):
        for i in range(ROWS[site]):
            scenario = {}
            if site == "1E":
                plans = {"gate": {"until": 160}}
                scenario = {"pace": "fast", "variant": "book"}
            elif site == "3A":
                scenario = {
                    "access": "hand",
                    "arrowCount": 13,
                    "variant": "default",
                    "localWatch": True,
                }
                plans = {"watch": {"until": 4530}}
            else:
                plans = {
                    "immediate": {},
                    "open": {"releaseAt": 56},
                    "middle": {"releaseAt": 57},
                    "late": {"releaseAt": 58},
                    "restart": {"releaseAt": 58},
                }
            for name, choice in plans.items():
                if site == "3E":
                    scenario = {"variant": "restart" if name == "restart" else "chant"}
                arms = ["single", "post"]
                if i == 0 and name in ("gate", "watch", "immediate"):
                    arms = ["old", "copy"] + arms
                if site == "3E":
                    arms += ["clock"]
                yield {
                    "seed": offset + i,
                    "site": site,
                    "part": p,
                    "scenario": scenario,
                    "choice": choice,
                    "window": name,
                    "arms": arms,
                }


def editions(root, site):
    p = cases.parent(root, site)
    return [
        str(p),
        str(cases.adapt(root, site, p)),
        str(cases.adapt(root, site, p, True)) if site == "3E" else "-",
    ]


def run(root, n, sites):
    require(
        1 <= n <= 16 and not root.resolve().is_relative_to(ROOT.resolve()),
        "external physical workers",
    )
    for site in sites:
        programs = editions(root, site)
        base = root / "proof" / site
        base.mkdir(parents=True, exist_ok=True)
        jobs = []
        pending = {}
        for q in inputs(site):
            f = base / (digest(q) + ".json")
            if f.exists():
                record = json.loads(f.read_bytes())
                require(
                    record["q"] == q
                    and record["codes"] == [Path(v).name for v in programs]
                    and record["runner"] == digest(CODE.read_text()),
                    "stale receipt",
                )
                continue
            cmd = [
                "node",
                "--v8-pool-size=1",
                str(CODE),
                site,
                *programs,
                json.dumps([q]),
            ]
            jobs.append(
                Job(digest(q), cmd, timeout=450, env={"UV_THREADPOOL_SIZE": "1"})
            )
            pending[digest(q)] = q, f
        print(site, len(jobs), flush=True)
        issues = []
        for i in range(0, len(jobs), 32):
            for t in run_jobs(jobs[i : i + 32], min(4 if site == "3A" else 16, n)):
                q, path = pending[t.key]
                if t.timed_out or t.error or t.exitcode or t.stdout_truncated:
                    issues.append([q, t.stderr.decode(errors="replace")[:1324]])
                    continue
                result = json.loads(t.stdout)
                require(result["q"] == q and not result["rankEligible"], "wrong case")
                with path.open("xb") as f:
                    f.write(
                        encode(
                            result
                            | {
                                "codes": [Path(v).name for v in programs],
                                "runner": digest(CODE.read_text()),
                            }
                        )
                    )
            print(i, site, len(issues), flush=True)
            if issues:
                require(False, str(issues[0]))


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3:] or ["1E", "3E", "3A"])
