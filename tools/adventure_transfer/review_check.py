"""Check forecast isolation using real record subsets, then reproduce the main linear fit by augmented least squares."""

import sys
from itertools import product
from pathlib import Path

import numpy as np

from gap_records import DIST, ROLE, TASKS, archive, need, read
from holdout import FITS, WAVES, extract, features, stage_test


def verify(root, directory):
    groups, archive_rows, _, second, proof = archive(root)
    signed = read(directory / "holdout.json")
    need(proof == signed["inputs"], "changed evidence")
    seals = {}
    for r in signed["main"]:
        if r["subset"] == "all":
            seals[r["task"], r["grid"], r["fromPair"]] = r["proof"]
    output = []
    for task, mode in product(TASKS, DIST):
        for side, train, test in WAVES:
            # Keep only the endpoint on the test side. A read of any
            # position, spell, participant status or step now raises KeyError.
            exposed = {(task, mode, w): archive_rows[task, mode, w] for w in train}
            for w in test:
                exposed[task, mode, w] = {
                    c: [{"finish": r["finish"]} for r in row]
                    for c, row in archive_rows[task, mode, w].items()
                }
            params = (task, groups, mode, side, train, test, "all", "main")
            data, _, pred = stage_test(exposed, *params)
            need(seals[task, mode, side] == data["proof"], "read a hidden field")
            # Exchange entire validation outcomes between existing trios.
            # This is a negative audit, never a new sample.
            for w in test:
                m = exposed[task, mode, w]
                exposed[task, mode, w] = {
                    k: m[t] for k, t in zip(groups, reversed(groups), strict=True)
                }
            check, _, changed = stage_test(exposed, *params)
            need(
                check["proof"] == data["proof"]
                and any(a[-2:] != b[-2:] for a, b in zip(pred, changed, strict=True)),
                "outcome leakage",
            )
            h, s = extract(groups, archive_rows, task, mode, train)
            y1 = h[0, :, ROLE[0]] - h[0, :, ROLE[1]]
            y2 = h[1, :, ROLE[0]] - h[1, :, ROLE[1]]
            avg = np.mean([y1, y2])
            C = np.vstack([features(groups)] * 2)
            H = np.vstack([h[n][:, [0, 14, 25]] for n in range(2)])
            X = np.column_stack([C, H])
            errors = []
            for ix, A in enumerate([C, H, X, np.column_stack([X, np.vstack(s)])]):
                B = A[:, A.std(0) > 1e-9]
                B = (B - B.mean(0)) / B.std(0)
                rows = np.vstack([B, np.sqrt(len(B) / 4) * np.eye(B.shape[1])])
                y = np.concatenate([y2 - avg, y1 - avg, np.zeros(B.shape[1])])
                weights = np.linalg.lstsq(rows, y, rcond=None)[0]
                independent = avg + 0.5 * (B[:286] @ weights + B[286:] @ weights)
                errors.append(
                    np.max(np.abs(independent - np.array([z[5 + ix] for z in pred])))
                )
            need(max(errors) < 1e-10, "independent estimator")
            try:
                stage_test(
                    exposed, task, groups, mode, side, train, train, "all", "main"
                )
            except ValueError as e:
                need("independent batches" in str(e), "unexpected error")
            else:
                raise ValueError("reused held-out outcomes")
            output.append([task, mode, side, float(max(errors))])
    print(
        "isolated",
        len(output),
        "panels and",
        len(output) * 286 * len(FITS),
        "forecasts, maximum absolute error",
        max(x[-1] for x in output),
    )


if __name__ == "__main__":
    verify(*map(Path, sys.argv[1:]))
