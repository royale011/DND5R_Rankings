"""Real public-scope scoring on a verified, unchanged local release. No writes to it."""

from pathlib import Path
from time import perf_counter_ns, process_time_ns
from statistics import median
import sys, json
from strength.scope import public_keys
from strength.scoring import Scores
from strength.policy import Policy
from strength.storage import ROOT, checksum
from strength.adventure.validation import encode, digest
from strength.adventure.chain_catalog import require


def evaluate(folder, receipt):
    require(not receipt.exists(), "new receipt")

    def files():
        return {
            n: checksum(folder / n)
            for n in ("baseline.sqlite3", "score-basis.sqlite3", "public-scope.csv")
        }

    version = json.loads(
        (ROOT / "docs/work-notes/structures-20261229/storage.json").read_bytes()
    )["versions"][1]["source"]
    old = files()
    manifest = folder.parents[1] / "releases" / folder.name / "release.json"
    require(
        checksum(manifest)
        == "b2ee970b594dee6059a5d2bd71dd69ed3a18e7e476c1ea31ce06641a429c04d4",
        "wrong manifest",
    )
    index = json.loads(manifest.read_bytes())["files"]
    require(all(index[k]["sha256"] == v for k, v in old.items()), "unregistered file")
    require(old["score-basis.sqlite3"] == version, "unknown release")
    scope = public_keys(folder)
    require(len(scope) == 559, "edition scope")

    def load():
        return Scores(folder, include_keys=scope)

    start = perf_counter_ns()
    book = load()
    from collections import Counter

    tiers = Counter(t for sid, t in book.coverage)
    require(tiers == {1: 559, 2: 559, 3: 537, 4: 537}, "uneven tier count changed")
    prepared = (perf_counter_ns() - start) / 1e6
    timings = []
    proofs = []
    # Demonstrate two distinct requests. Never reuse a precalculated score.
    for i in range(10):
        policy = Policy(teams=(0.5, 0.5) if i % 2 == 0 else (0.75, 0.25))
        rows = {}
        for mode in ("load", "warm") if i % 4 in (0, 1) else ("warm", "load"):
            wall = perf_counter_ns()
            cpu = process_time_ns()
            current = book if mode == "warm" else load()
            after = perf_counter_ns()
            trial = current.evaluate(policy)
            del current
            cpu = process_time_ns() - cpu
            end = perf_counter_ns()
            timings.append(
                dict(
                    mode=mode,
                    iteration=i,
                    loadMS=(after - wall) / 1e6,
                    totalMS=(end - wall) / 1e6,
                    cpuMS=cpu / 1e6,
                )
            )
            rows[mode] = trial
        require(
            len(rows["load"]) == 2192 and rows["load"] == rows["warm"], "changed scores"
        )
        proofs.append(
            digest(
                [
                    [
                        k,
                        v.primary.continuous,
                        v.alternate.continuous,
                        v.primary.environment,
                    ]
                    for k, v in sorted(trial.items())
                ]
            )
        )
    require(
        len(set(proofs)) == 2 and files() == old,
        "stale edition or ineffective contrast",
    )
    medians = {
        mode: median(q["totalMS"] for q in timings if q["mode"] == mode)
        for mode in ("load", "warm")
    }
    receipt.write_bytes(
        encode(
            dict(
                records=timings,
                scores=2192,
                tiers=tiers,
                subjects=len(scope),
                setupMS=prepared,
                files=old,
                proof=proofs,
                medians=medians,
                rankEligible=False,
            )
        )
    )
    print(medians)


if __name__ == "__main__":
    evaluate(*map(Path, sys.argv[1:3]))
