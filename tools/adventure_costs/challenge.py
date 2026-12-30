"""Independent lanes, protected rejoin and a positive control for a newly usable action."""

import gzip
import sys
import time
from pathlib import Path

import batch
import bench
import boost
import continuation as con
import dependencies
import fire

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode


def area_cases():
    # Keep both access families and both grids. Test only the attested grant.
    return [(ids, h) for ids, h in bench.tasks("2A") if h[1] in (1, 3)]


def power(raw, day):
    if day == "2A":
        fire.pin()
        fire.alternative(raw)


def unchanged(text, day):
    return text


def compile_area(cache, root, base, fast, overlay=None):
    def action(raw, day):
        if overlay:
            overlay[0](raw, day)
        power(raw, day)

    runner = overlay[1] if overlay else unchanged
    for name, code in ((base, None), (fast, (boost.files, boost.driver))):
        bench.prepare(
            cache, root / "runtime", name, extras=(action, runner), accelerate=code
        )


def raw_equal(paths):
    data = [gzip.decompress(p.read_bytes()) for p in paths]
    require(
        len(data) > 1 and all(body == data[0] for body in data[1:]),
        ("output changed", paths[0].name),
    )
    return data[0]


def cross(root, cache):
    code = root / "b3"
    con.independent(cache, code, root / "split", "Cleric")
    for ids, h in bench.tasks("3A"):
        for i in ids:
            raw_equal(
                [batch.file(root / z, i, h) for z in ("ref-3A", "quick-3A", "split")]
            )
    t = time.perf_counter()
    table = dependencies.compile_cards(dependencies.cards(root, "3A"), "3A")
    con.eligibility([r[1] for r in table["Cleric"]], "3A")
    entry, setup = con.entry(cache, code, root / "offering", "Cleric")
    initial = time.perf_counter() - t
    unit, seconds, records = con.resume(
        cache, code, root / "compact", "Cleric", entry, proof={"Cleric": con.BUNDLE}
    )
    t = time.perf_counter()
    evidence = con.confirm(root / "ref-3A", records)
    cost = time.perf_counter() - t
    (root / "accepted.json").write_bytes(
        encode(
            {
                "proof": evidence,
                "witness": digest(entry),
                "input": initial,
                "members": setup,
                "time": seconds,
                "review": cost,
                "packs": unit["packs"],
                "rankEligible": False,
            }
        )
    )
    print("resume", initial, seconds, cost, flush=True)


def stress(root, cache):
    origin, fast = root / "wide", root / "fast-wide"
    compile_area(cache, root, origin, fast)
    for path, name in [(origin, "orig-wide"), (fast, "new-wide")]:
        bench.execute(
            cache,
            path,
            root / name,
            "2A",
            "Cleric",
            area_cases(),
            per=4,
            reverse=path == fast,
        )


if __name__ == "__main__":
    {"stress": stress, "cross": cross}[sys.argv[1]](*map(Path, sys.argv[2:]))
