"""Disposable counterfactual. No analytic value is ever inserted into a signed dice store."""

from pathlib import Path
import os, json, sys
from time import perf_counter_ns as now
from unittest.mock import patch
from collections import Counter
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode, digest
from strength.damage import rebuild, rebuild_worker as worker, sampler
from totals import rolls, load
from meter import evidence
from numerical import SUB, compare, portfolio, runsolver
from reissue import physical, stamp
from finite import line, supported
from screen import experiment


def run(shared, archive, parent, binary, out, scope, policy="compatibility"):
    require(
        scope in ("keep", "choose", "incremental", "incrementalFull", "all", "allFull"),
        "method",
    )
    require(
        not out.exists() and out.resolve().is_relative_to("/tmp"), "isolated output"
    )
    out.mkdir()
    # The old result is only consulted by the controlled comparisons. New jobs
    # (even on rerouting) use the same current solver for all excluded shapes.
    start = now()
    os.environ.update(DND5R_DPR_SHARED=str(shared), DND5R_RESOURCE_ARCHIVES="0")
    history = scope in ("keep", "choose")
    inc = scope.startswith("incremental")
    kind = "full" if scope.endswith("Full") else "cap"
    prior = rolls(archive) if history else {}
    if inc:
        evidence(parent, shared, SUB)
    pool = rolls(parent) if inc else {}
    setup = now()
    counts = Counter()
    seen = {}
    rounds = {n: set() for n in (256, 2048, 8192)}
    streams = []
    origin = sampler.Sampler.numeric

    def numerical(self, jobs, n, seed):
        t = now()
        keys = []
        incoming = {}
        for j in jobs:
            q = physical(j)
            h = stamp(q, n, seed)
            keys.append(h)
            if h not in self.values:
                incoming[h] = q
        rounds[n].update(k.hex() for k in keys)
        streams.append([n, [k.hex() for k in keys]])
        counts["asked"] += len(keys)
        counts["combined"] += len(keys) - len(incoming)
        inputs = {}
        for k, v in incoming.items():
            z = supported(v)
            # A legacy sampled answer is not an analytical answer, even if
            # it belongs to the same parent at the same seed and resolution.
            if k in pool and z:
                counts["sampledPriorBypassed"] += 1
            if k in pool and not z:
                self.values[k] = json.loads(pool[k])
                counts["baseReused"] += 1
                continue
            if z and not (scope == "keep" and n == 256):
                inputs[k] = line(v, n, z)
            elif k in prior:
                self.values[k] = json.loads(prior[k])
                counts["replayed"] += 1
            else:
                counts["normal"] += 1
        issued = now()
        if inputs:
            values = runsolver(binary, "".join(inputs.values()).encode(), kind)
            for k, r in zip(inputs, values, strict=True):
                require(r.mass_residual < 1e-10 and 0 <= r.kill <= 1, "mass")
                self.values[k] = r.observation()
                counts["numerical"] += 1
                counts["ns"] += r.solve_ns
        answered = now()
        counts["costToPrepare"] += issued - t
        counts["numericalWithIPC"] += answered - issued
        ans = origin(self, jobs, n, seed)
        done = now()
        counts["rest"] += done - answered
        for k, r in zip(keys, ans, strict=True):
            require(seen.setdefault(k, r) == r, "conflict")
        return ans

    work = out / "trial-only"
    with (
        experiment(policy) as comparisons,
        patch.object(sampler.Sampler, "numeric", numerical),
    ):
        values = worker.run(
            work,
            shared,
            identity=[SUB],
            levels=[13],
            source_revision="experiment-LAW2-" + policy + "-" + scope,
        )
    proof = rebuild.verify(work, values["edition"])
    require(
        proof["complete"]
        and proof["fixed_cards"] == 18
        and counts["normal"] == values["counts"]["actual_new_dice_jobs"],
        "lost rows",
    )
    signed = now()
    reference = portfolio(archive)
    result = compare(reference, portfolio(work))
    original = rolls(archive)
    result.update(
        requestsSHA=digest(streams),
        mode=scope,
        screenPolicy=policy,
        examined=dict(comparisons),
        format="LAW2",
        selectionMargin="separate policy",
        analyticSamplingSE=None,
        analyticNumericErrorBound=None,
        previous=len(original),
        requests=len(seen),
        unexpected=len(seen.keys() - original.keys()),
        omitted=len(original.keys() - seen.keys()),
        counts=dict(counts),
        fixed=proof["fixed_cards"],
        clock=[start, setup, signed, now()],
        numericalVariant=True,
        rankEligible=False,
    )
    prior_orders = load(archive.parent / "dice/requests.json")
    result["stageEdits"] = {}
    for n, observed in rounds.items():
        original_keys = {h for _, _, m, keys in prior_orders if m == n for h in keys}
        result["stageEdits"][str(n)] = [
            len(original_keys),
            len(observed),
            len(observed - original_keys),
            len(original_keys - observed),
        ]
        if n == 256 or (scope == "keep" and n == 8192):
            require(
                [r[1] for r in streams if r[0] == n]
                == [r[3] for r in prior_orders if r[2] == n],
                ("changed initial screen", n),
            )
    if scope == "choose":
        require(comparisons["analytic"] + comparisons["mixed"] > 0, "missed screening")
    if scope == "keep":
        require(
            not any(r["added"] or r["removed"] for r in result["summary"]),
            "changed retained menu",
        )
    (out / "comparison.json").write_bytes(encode(result))
    print(
        scope,
        (signed - start) / 1e9,
        dict(counts),
        result["unexpected"],
        result["omitted"],
        flush=True,
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:6]), *sys.argv[6:])
