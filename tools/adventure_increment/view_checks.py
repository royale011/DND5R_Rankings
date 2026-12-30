"""Paired trials of local read reuse. One disposable edition for all modes."""

import sys, subprocess, os
from pathlib import Path
from time import perf_counter_ns as clock
from gate_pool import accepted, key
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from twins import archive
from totals import load


def run(data, root, out):
    require(not out.exists() and out.resolve().is_relative_to("/tmp"), "scratch")
    out.mkdir()
    old = archive()
    inputs = load(data / "all.json")
    bundle = root / (root / "address").read_text().strip()
    checks = []
    for phase, offset in enumerate((0, 282)):
        # Every profile family and both rulers appear in each encounter panel.
        cases = [inputs[(offset + i) * 22 + i] for i in range(22)]
        if phase:
            cases.reverse()
        q = out / f"{phase}.input"
        q.write_bytes(encode(cases))
        first = None
        options = ("none", "step", "guards", "both")
        for candidate in options if phase == 0 else reversed(options):
            dest = out / f"{phase}-{candidate}.rows"
            begin = clock()
            subprocess.run(
                ["node", "--v8-pool-size=1", root / "run.mjs", bundle, q, dest],
                check=True,
                env={**os.environ, "D5R_READ": candidate},
            )
            play = clock()
            raw = dest.read_bytes()
            require(first is None or first == raw, "changed receipt")
            first = raw
            items = load(dest)
            require([req for req, answer in items] == cases, "wrong order")
            for req, answer in items:
                accepted(req, answer)
                require(key(req) in old, "unregistered comparison")
            with dest.open("rb") as f:
                os.fsync(f.fileno())
            require(dest.read_bytes() == raw, "not persisted")
            metrics = load(dest.with_suffix(".rows.stats"))
            checks.append(
                dict(
                    start=begin,
                    end=clock(),
                    played=play,
                    phase=phase,
                    method=candidate,
                    orders=digest(cases),
                    responses=digest(items),
                    metrics=metrics,
                )
            )
            print(phase, candidate, metrics, flush=True)
    (out / "internal.json").write_bytes(
        encode(dict(edition=bundle.name, rows=checks, rankEligible=False))
    )


def summarize(root, dest, label):
    rows = load(root / (label + "-data") / "internal.json")
    c = load(root / (label + ".json"))
    require(c["status"] == 0, "incomplete")
    for r in rows["rows"]:
        a, b = [r.pop(key) for key in ("start", "end")]
        r["play"] = r.pop("played") - a
        r["wall"] = b - a
        r["hold"] = sum(
            max(0, min(b, c["origin"] + y) - max(a, c["origin"] + x))
            for x, y in c["intervals"]
        )
        r["active"] = r["wall"] - r["hold"]
        print(r["phase"], r["method"], round(r["active"] / 1e9, 3))
    rows["outer"] = c["wall"]
    rows["pause"] = sum(b - a for a, b in c["intervals"])
    dest.write_bytes(encode(rows))


if __name__ == "__main__":
    if sys.argv[1] == "report":
        summarize(*map(Path, sys.argv[2:4]), sys.argv[4])
    else:
        run(*map(Path, sys.argv[1:4]))
