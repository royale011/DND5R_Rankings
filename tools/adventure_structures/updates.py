"""Adversarial incremental trials. Synthetic changes are not new source projections."""

import hashlib
import json
import random
import subprocess
import sys
from pathlib import Path


def require(ok):
    if not ok:
        raise ValueError("incremental output differs")


def experiment(data, exe, full, work, fold=None):
    text = data.read_text(encoding="ascii").splitlines()
    require(
        hashlib.sha256(data.read_bytes()).hexdigest()
        == "8550e17d0dada036a05b284bc954abe9baa7147972bc46a36ab237ecdaaf5911"
    )
    first = 14
    bases = list(map(int, text[1].split()))

    def change(rows, index, **kw):
        vals = rows[first + index].split()
        fields = {
            "eye": 3,
            "speak": 6,
            "press": 9,
            "sleight": 12,
            "speed": 15,
            "swift": 16,
            "dex": 17,
        }
        for k, v in kw.items():
            vals[fields[k]] = str(v)
        rows[first + index] = " ".join(vals)

    def draw(rows):
        return ("\n".join(rows) + "\n").encode("ascii")

    def row(raw, i):
        return raw[5760 * i : 5760 * (i + 1)]

    def execute(old, new):
        a, b = work / "prior.txt", work / "now.txt"
        a.write_bytes(draw(old))
        b.write_bytes(draw(new))
        delta = work / "patched"
        ref = work / "independent"
        result = subprocess.check_output([exe, a, b, delta], timeout=20)
        subprocess.run(
            [full, "1", "1", b, ref], check=True, capture_output=True, timeout=20
        )
        baseline = ref.read_bytes()
        require(len(baseline) == 3260160 and delta.read_bytes() == baseline)
        if fold:
            subprocess.run(
                [fold, "1", "1", b, ref, "full", "fold"],
                check=True,
                capture_output=True,
                timeout=20,
            )
            require(ref.read_bytes() == baseline)
        return baseline, [json.loads(v) for v in result.splitlines()]

    a = text.copy()
    # Two different potential leads. In the original environment a faster
    # helper or a higher check can hide the difference in every reported cell.
    require(not {1, 3}.intersection(bases))
    a[first + 3] = a[first + 1]
    change(a, 1, eye=3, sleight=1)
    change(a, 3, eye=2, sleight=1)
    cases = {}
    orig, _ = execute(text, text)
    latent, _ = execute(a, a)
    require(row(latent, 1) == row(latent, 3))
    team = a.copy()
    change(team, bases[1], eye=1)
    split, runs = execute(a, team)
    require(row(split, 1) != row(split, 3))

    def log(k, x, y, t):
        diff = sum(row(x, i) != row(y, i) for i in range(566))
        cases[k] = {
            "rows": diff,
            "measurements": t,
            "proof": hashlib.sha256(y).hexdigest(),
        }

    log("hidden-by-faster-helper", latent, split, runs)
    log("reverse", split, *execute(team, a))
    for label in [
        "as-is",
        "new-observable",
        "weight",
        "helper",
        "two-helpers",
        "all-helpers",
        "new-partition",
        "scene",
    ]:
        new = text.copy()
        if label == "new-observable":
            change(new, 1, eye=9, sleight=6, speed=35)
        if label == "weight":
            weights = new[first + 2].split()
            require(weights[0] == "2")
            weights[2], weights[18] = weights[18], weights[2]
            new[first + 2] = " ".join(weights)
        if label in ("helper", "two-helpers", "all-helpers"):
            n = {"helper": 1, "two-helpers": 2, "all-helpers": 13}[label]
            for j in bases[:n]:
                change(new, j, speed=45, eye=8)
        if label == "new-partition":
            new[first + bases[8]] = text[first]
        if label == "scene":
            new[2] = "40 0 0 0"
        log(label, orig, *execute(text, new))
    rng = random.Random(20261229)
    for _ in range(12):
        new = text.copy()
        for i in rng.sample(bases + [1, 2, 3], rng.randint(1, 8)):
            change(
                new,
                i,
                eye=rng.randint(-2, 12),
                speed=rng.choice((25, 30, 35, 50)),
                dex=rng.randint(-2, 10),
                swift=rng.randrange(2),
                press=rng.randint(-4, 10),
                sleight=rng.randint(-1, 10),
            )
        execute(text, new)
    return {
        "columns": ["deltaMS", "fullMS", "calls", "allCalls", "reused", "fresh"],
        "cases": cases,
        "additional": 12,
    }


if __name__ == "__main__":
    root = Path(sys.argv[1])
    import tempfile

    work = Path(tempfile.mkdtemp(dir=root, prefix="delta-verify-"))
    result = experiment(root / "mine.txt", root / "delta", root / "mine", work)
    (root / "increment.json").write_text(
        json.dumps(result, sort_keys=True), encoding="ascii"
    )
    for name, r in result["cases"].items():
        print(name, r["rows"], r["measurements"][0])
