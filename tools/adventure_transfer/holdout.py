"""Held-out contrasts on fixed rosters. Nothing here creates a character, event or game roll."""

import csv
import hashlib
import json
import sys
from itertools import combinations, product
from pathlib import Path

import numpy as np

from gap_records import COSTS, DIST, PHASES, ROLE, TASKS, archive, need

FITS = ("class", "total", "both", "plus")
FOCUS = {
    "pair": ROLE,
    "devotion": (25, 0),
    "berserker": (14, 0),
    "replacement": (0, None),
}
OPTIONS = ("main", "narrow", "strong", "progress", "orthogonal", "interactions")
WAVES = (("earlier", (0, 1), (2, 3)), ("confirm", (2, 3), (0, 1)))


def mean(a):
    return float(np.mean(a))


def root_mse(error):
    return float(np.sqrt(np.mean(error**2)))


def clean(a):
    return np.where(abs(a) < 1e-12, 0, a)


def serialize(x):
    if isinstance(x, np.generic):
        return serialize(x.item())
    if isinstance(x, dict):
        return {k: serialize(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [serialize(v) for v in x]
    if isinstance(x, float):
        return round(x, 10)
    return x


def signature(a):
    return hashlib.sha256(
        json.dumps(
            serialize(a), sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


def features(trios):
    classes = sorted(set.union(*(set(k) for k in trios)))
    return np.array([[float(name in k) for name in classes] for k in trios])


def extract(trios, data, task, g, waves, *, outcomes_only=False):
    blocks = [[data[task, g, i][k] for k in trios] for i in waves]
    final = np.array(
        [[[x["finish"] for x in actors] for actors in rows] for rows in blocks], float
    )
    if outcomes_only:
        need(
            final.shape == (2, len(trios), 41) and set(np.unique(final)) <= {0.0, 1.0},
            "incomplete outcome",
        )
        return final
    stages = np.array(
        [
            [[actors[0][k] for k in PHASES[task] + COSTS] for actors in rows]
            for rows in blocks
        ],
        float,
    )
    need(
        final.shape == (2, len(trios), 41) and set(np.unique(final)) <= {0.0, 1.0},
        "incomplete block",
    )
    return final, stages


def standard(x):
    centered = x - x.mean(axis=0)
    scale = centered.std(axis=0)
    select = scale > 1e-9
    return centered[:, select] / scale[select]


def project(x, y, shrink):
    z = standard(x)
    if not z.shape[1]:
        return np.full(len(y), mean(y))
    return clean(
        y.mean()
        + z
        @ np.linalg.solve(
            z.T @ z + np.eye(z.shape[1]) * (len(z) * shrink), z.T @ (y - y.mean())
        )
    )


def contrast(arr, first, other):
    return arr[:, :, first] - (arr[:, :, other] if other is not None else 0)


def fitted(classes, hist, stages, first, other, task, policy):
    # Only two PAST waves enter here. Fit one prior wave to the other
    # in both directions, then average forecasts made from the two histories.
    n = len(classes)
    need(
        hist.shape[0] == 2 and hist.shape[1] == n and stages.shape[:2] == (2, n),
        "train",
    )
    shrink = {"narrow": 0.0625, "strong": 1}.get(policy, 0.25)
    indices = sorted({0, first, other} - {None})
    outcome = contrast(hist, first, other)
    y = outcome[::-1].reshape(-1)
    h = hist[:, :, indices].reshape(2 * n, -1)
    x = np.tile(classes, (2, 1))
    if policy == "interactions":
        x = np.column_stack(
            [x, *[x[:, i] * x[:, j] for i, j in combinations(range(x.shape[1]), 2)]]
        )
    joint = np.column_stack((x, h))
    more = stages.reshape(2 * n, -1)
    if policy == "progress":
        more = more[:, : len(PHASES[task])]
    if policy == "orthogonal":
        basis = np.column_stack([np.ones(len(y)), joint])
        more = more - basis @ np.linalg.lstsq(basis, more, rcond=None)[0]
    return {
        k: clean(project(z, y, shrink).reshape(2, n).mean(axis=0))
        for k, z in zip(
            FITS, (x, h, joint, np.column_stack((joint, more))), strict=True
        )
    }


def readout(pred, actual, first, other):
    diff = contrast(actual, first, other)
    y = diff.mean(axis=0)
    results = {}
    for k, z in pred.items():
        err = z - y
        body = dict(
            rmse=100 * root_mse(err),
            mae=100 * mean(abs(err)),
            bias=100 * mean(err),
            prediction=100 * mean(z),
            real=100 * mean(y),
            wave=[100 * root_mse(v - z) for v in diff],
        )
        if other is not None:
            pick = 0.5 + np.sign(z) / 2
            a, b = actual[:, :, first], actual[:, :, other]
            body.update(
                chosen=float((a * pick + b * (1 - pick)).sum()),
                fixed=[float(a.sum()), float(b.sum())],
                chooseA=float(len(actual) * pick.sum()),
            )
        results[k] = body
    return results


def checks(a):
    return {
        "gain": a["both"]["rmse"] - a["plus"]["rmse"],
        "absolute": a["both"]["mae"] - a["plus"]["mae"],
        "perWave": [
            x - y for x, y in zip(a["both"]["wave"], a["plus"]["wave"], strict=True)
        ],
    }


def residual(y, base, plus, groups):
    def stat(ids):
        return 100 * (root_mse((y - base)[ids]) - root_mse((y - plus)[ids]))

    names = sorted(set.union(*map(set, groups)))
    gains = [stat([i for i, k in enumerate(groups) if name not in k]) for name in names]
    return dict(
        withoutOneRange=[min(gains), max(gains)],
        wins=sum(d > 1e-10 for d in gains),
        total=len(gains),
        withStrong=stat(
            [i for i, k in enumerate(groups) if {"Monk", "Barbarian"}.intersection(k)]
        ),
        withoutStrong=stat(
            [
                i
                for i, k in enumerate(groups)
                if not {"Monk", "Barbarian"}.intersection(k)
            ]
        ),
    )


def stage_test(raw, task, trios, g, side, train, test, subset, mode):
    need(
        tuple(train) + tuple(test) in ((0, 1, 2, 3), (2, 3, 0, 1)),
        "independent batches",
    )
    classes = features(trios)
    history, features_ref = extract(trios, raw, task, g, train)
    labels = list(FOCUS.items())
    suite = [(j, 0) for j in range(1, 41)]
    estimates = {
        (i, j): fitted(classes, history, features_ref, i, j, task, mode)
        for i, j in set(list(FOCUS.values()) + suite)
    }
    # Freeze the predictions and the member ordering before accessing
    # any validation outcomes. No held-out fields enter grouping.
    proof = signature(
        [
            [i, j, [x.tolist() for x in estimates[i, j].values()]]
            for i, j in [*FOCUS.values(), *suite]
        ]
    )
    future = extract(trios, raw, task, g, test, outcomes_only=True)
    body = {}
    tests = []
    forecasts = []
    for label, (i, j) in labels:
        pred = estimates[i, j]
        focus = readout(pred, future, i, j)
        y = contrast(future, i, j).mean(axis=0)
        body[label] = dict(
            stats=focus,
            delta=checks(focus),
            slices=residual(y, pred["both"], pred["plus"], trios),
        )
        if label == "pair" and mode == "main":
            for k, names in enumerate(trios):
                forecasts.append(
                    [
                        task,
                        g,
                        side,
                        subset,
                        "/".join(names),
                        *[float(pred[m][k]) for m in FITS],
                        *map(float, contrast(future, i, j)[:, k]),
                    ]
                )
    for i, j in suite:
        item = readout(estimates[i, j], future, i, j)
        tests.append(
            [i, *[item[x]["rmse"] for x in FITS], *[item[x]["mae"] for x in FITS]]
        )
    series = np.array([r[1:5] for r in tests])
    rms = np.sqrt((series**2).mean(axis=0))
    body["all40"] = dict(
        rmse=dict(zip(FITS, rms)),
        improved=int((series[:, 2] - series[:, 3] > 1e-10).sum()),
        worse=int((series[:, 2] - series[:, 3] < -1e-10).sum()),
        gain=rms[2] - rms[3],
    )
    return (
        dict(
            task=task,
            grid=g,
            fromPair=side,
            subset=subset,
            model=mode,
            trios=len(trios),
            n=2 * len(trios),
            proof=proof,
            results=body,
        ),
        tests,
        forecasts,
    )


def counts(x, y):
    return [
        int(np.sum((x == a) & (y == b))) for a, b in [(1, 1), (1, 0), (0, 1), (0, 0)]
    ]


def verify_observations(keys, raw, fast):
    low = [k for k in keys if "Bard" not in k]
    rows = []
    for side, train, test in WAVES:
        for g in DIST:
            a, b = ROLE
            sample = [(w, k) for w in test for k in low]
            x, y = [
                np.array([raw["colossus", g, w][k][p]["finish"] for w, k in sample])
                for p in (a, b)
            ]
            histories = extract(low, raw, "colossus", g, train)
            marker = histories[1][:, :, PHASES["colossus"].index("ready")].sum(0)
            group = np.tile(marker, 2)

            def bymark(n, group=group, x=x, y=y, sample=sample):
                flag = group == n
                return dict(
                    n=int(flag.sum()),
                    counts=counts(x[flag], y[flag]),
                    strong=sum(
                        int(keep and bool({"Monk", "Barbarian"}.intersection(k)))
                        for keep, (_, k) in zip(flag, sample)
                    ),
                )

            assign = float(np.sum(0.5 * (x + y) + 0.5 * (group - 1) * (x - y)))
            row = dict(
                grid=g,
                fromPair=side,
                n=len(x),
                main=counts(x, y),
                assign=assign,
                fixed=[int(x.sum()), int(y.sum())],
                groups=[bymark(j) for j in (0, 1, 2)],
            )
            if side == "earlier" and g == "square":
                l, r = [np.array([fast[g, w][k][p] for w, k in sample]) for p in (a, b)]
                both = np.array(
                    [
                        all(raw["colossus", g, w][k][p]["acquired"] for p in ROLE)
                        for w, k in sample
                    ]
                )
                row.update(
                    pairPickup=counts(x[both], y[both]),
                    repeat=counts(l[(x - y) == 1], r[(x - y) == 1]),
                    reverse=counts(l[(x - y) == -1], r[(x - y) == -1]),
                    sameArm=[counts(l, x), counts(r, y)],
                )
                need(
                    row["main"] == [267, 49, 49, 75]
                    and sum(row["pairPickup"]) == 363
                    and row["pairPickup"][1:3] == [36, 16]
                    and row["repeat"][0] == 21
                    and row["assign"] == 332.5
                    and row["groups"][2]["strong"] == 126,
                    "independent reproduction",
                )
                need(
                    [p["counts"][1:3] for p in row["groups"]]
                    == [[18, 36], [11, 8], [20, 5]],
                    "unreproduced conditional",
                )
            if side == "confirm" and g == "alternating":
                need(assign == 318 and row["fixed"][1] == 320, "negative control")
            rows.append(row)
    return rows


def store(folder, name, head, rows):
    with (folder / name).open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(head)
        for row in rows:
            need(len(row) == len(head), "columns")
            w.writerow(serialize(row))


def run(root, out):
    trios, data, fast, relief, proof = archive(root)
    check = verify_observations(trios, data, fast)
    out.mkdir()
    items = []
    individuals = []
    forecasts = []
    robust = []
    for side, train, test in WAVES:
        for task, g in product(TASKS, DIST):
            for subset, keys in [
                ("all", trios),
                ("noBard", tuple(k for k in trios if "Bard" not in k)),
            ]:
                for mode in OPTIONS if subset == "all" else OPTIONS[:1]:
                    row, seats, rows = stage_test(
                        data, task, keys, g, side, train, test, subset, mode
                    )
                    if mode == "main":
                        items.append(row)
                        forecasts.extend(rows)
                        individuals.extend([[task, g, side, subset, *s] for s in seats])
                    r = row["results"]
                    robust.append(
                        [
                            task,
                            g,
                            side,
                            subset,
                            mode,
                            *[r[t]["delta"]["gain"] for t in FOCUS],
                            r["all40"]["gain"],
                            r["all40"]["improved"],
                        ]
                    )
    result = dict(
        eligible=False,
        inputs=proof,
        controls=check,
        features=PHASES,
        resources=COSTS,
        versions=np.__version__,
        main=items,
    )
    (out / "holdout.json").write_text(
        json.dumps(
            serialize(result),
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        )
        + "\n"
    )
    store(
        out,
        "review.csv",
        ["task", "grid", "from", "scope", "model", *FOCUS, "forty", "lowerRMSE"],
        robust,
    )
    store(
        out,
        "positions.csv",
        [
            "task",
            "grid",
            "from",
            "scope",
            "index",
            *[k + "RMSE" for k in FITS],
            *[k + "MAE" for k in FITS],
        ],
        individuals,
    )
    store(
        out,
        "pair.csv",
        ["task", "grid", "from", "scope", "party", *FITS, "out1", "out2"],
        forecasts,
    )
    print("OK", len(items), len(individuals), len(forecasts), len(robust))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
