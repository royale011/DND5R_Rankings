"""Supplementary test for two one-wave archives. No cross-archive training or scoring."""

import json
import sys
from pathlib import Path

import numpy as np

from gap_records import DIST, ROLE, archive, need, read, sha
from holdout import FITS, checks, clean, features, readout, serialize, signature


def previous(cohort, result, node, first, second):
    # Predict from one frozen wave, with no estimation on its successor.
    delta = result[:, first] - result[:, second]
    classes = cohort @ cohort.T
    np.fill_diagonal(classes, 0)
    totals = result[:, 0, None] == result[None, :, 0]
    np.fill_diagonal(totals, False)
    stage = node[:, None] == node[None, :]
    prior = np.full(len(delta), delta.mean())

    def local(weights, default):
        n = weights.sum(1)
        return np.divide(weights @ delta, n, out=default.copy(), where=n > 0)

    c = local(classes, prior)
    baseline = local(totals.astype(float), prior)
    joint = local(classes * totals, c)
    extra = classes * totals * stage
    additional = local(extra, joint)
    return {
        k: clean(v)
        for k, v in zip(
            FITS,
            (c, (baseline + delta) / 2, (joint + delta) / 2, (additional + delta) / 2),
            strict=True,
        )
    }, int((extra.sum(1) == 0).sum())


def one(name, task, grid, which, trios, y, phases):
    need(
        y.shape == (2, len(trios), 3)
        and phases.shape == y.shape[:2]
        and len(trios) == 286,
        "incomplete evidence",
    )
    history = y[which]
    x = features(trios)
    keys = {"pair": (1, 2), "first": (1, 0), "second": (2, 0)}
    forecasts = {
        k: previous(x, history, phases[which], *pair) for k, pair in keys.items()
    }
    stamp = signature(
        [
            [k, [[n, a.tolist()] for n, a in z.items()]]
            for k, (z, _) in forecasts.items()
        ]
    )
    out = {}
    held = 1 - which
    for k, pair in keys.items():
        predictions, stopped = forecasts[k]
        scores = readout(predictions, y[held : held + 1], *pair)
        out[k] = dict(stats=scores, delta=checks(scores), noMatch=stopped)
    return dict(
        archive=name,
        task=task,
        grid=grid,
        past=which + 1,
        test=held + 1,
        n=len(trios),
        results=out,
        proof=stamp,
    )


def pilot(root, compact, out):
    trios, _, _, rescue, _stats = archive(root)
    # Materialise matrices independently. IDs in these two sources
    # can coincide, but their action and equipment policies are distinct.
    receipts = read(compact)
    need(
        not receipts["formal"]
        and all(
            sha(root / "life-20261230" / k) == v for k, v in receipts["inputs"].items()
        ),
        "stale extraction",
    )
    local = {}
    for j, g, t, crew, stage, *v in receipts["data"]:
        key = j // 286, g, t, tuple(crew)
        need(
            key not in local
            and len(v) == 3
            and all(0 <= x <= receipts["mass"] for x in v),
            "duplicate",
        )
        local[key] = (v, stage)
    jobs = []
    for g in DIST:

        def response(n, trio, g=g):
            a = rescue[g, n + 2][trio]
            base = a[0]
            return [a[i]["value"] for i in (0, *ROLE)], 3 if base[
                "finish"
            ] else 2 if base["arrived"] else 0 if base["trip"] else 1

        def board(n, trio, g=g):
            v, stage = local[n, g, "station", trio]
            return [x / receipts["mass"] for x in v], stage

        def giant(n, trio, g=g):
            v, stage = local[n, g, "colossus", trio]
            return [x / receipts["mass"] for x in v], stage

        for label, task, get in [
            ("respond", "station", response),
            ("life", "station", board),
            ("life", "colossus", giant),
        ]:
            frozen = [[get(n, k) for k in trios] for n in range(2)]
            scores = np.array([[p[0] for p in v] for v in frozen])
            marks = np.array([[p[1] for p in v] for v in frozen])
            for wave in (0, 1):
                jobs.append(one(label, task, g, wave, trios, scores, marks))
    need(len(local) == 2288 and len(jobs) == 12, "partial")
    with out.open("x") as f:
        f.write(
            json.dumps(
                serialize(
                    dict(
                        eligible=False,
                        members=receipts["roles"],
                        compact=sha(compact),
                        scores=jobs,
                    )
                ),
                sort_keys=True,
                separators=(",", ":"),
                allow_nan=False,
            )
            + "\n"
        )
    print("read", len(jobs))


if __name__ == "__main__":
    pilot(*(Path(x) for x in sys.argv[1:]))
