"""Identify the boundary between required rule work and copying. One sealed input."""

from __future__ import annotations
import cProfile, gzip, json, sys, time, pstats, gc
from contextlib import ExitStack, nullcontext
from pathlib import Path
from unittest.mock import patch
from collections import Counter
from time import perf_counter_ns as tick
from strength.adventure import (
    volunteer_post,
    sortie_clock,
    light_patrol,
    landro_order,
    choice_giant,
)
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.node_memory import Budget, load, MiB
from strength.physical_workers import physical_cpus
import field


def monitor_trial(kit, base, previous, out):
    sys.path.insert(0, str(kit))
    from devices import guarded, limit

    cpus = physical_cpus()
    require(
        len(cpus) > 0 and not out.exists() and out.resolve().is_relative_to("/tmp"),
        "scope",
    )
    out.mkdir()
    guard = Budget(load(), recover=128 * MiB)
    require(guard.claim("field", 1280 * MiB, 1), "headroom")
    # Reference data are available only for the comparison after computation.
    archives = previous["primary"]
    with guarded(cpus) as (_, monitor):
        limit(cpus[:1])
        initial, pool, cases, setup = field.prepare(base)
        receipts = []
        with patch.object(field, "block_prior", lambda: None):
            for j in range(6):
                # Same 22 cases across both batches, interleave the two implementations.
                for variant in ("lean", "regular") if j % 2 else ("regular", "lean"):
                    block = out / (variant + str(j))
                    block.mkdir()
                    wait = tick()
                    while monitor() > 65 and tick() - wait < 90_000_000_000:
                        time.sleep(1)
                    cooled = monitor()
                    require(cooled < 74, "thermal limit")
                    gc.collect()
                    mark = tick()
                    measure = Counter()
                    prof = cProfile.Profile() if j == 5 else None
                    with ExitStack() as stack:
                        cfg = stack.enter_context(
                            light_patrol.lean(initial)
                            if variant == "lean"
                            else nullcontext(initial)
                        )
                        stack.enter_context(
                            patch.object(
                                field, "prepare", lambda _: (cfg, pool, cases, setup)
                            )
                        )
                        if j in (4, 5):
                            for unit in (
                                volunteer_post,
                                sortie_clock,
                                choice_giant,
                                landro_order,
                            ):
                                prior = unit.deepcopy
                                label = unit.__name__.split(".")[-1]

                                def copied(g, *a, _prior=prior, _label=label, **kw):
                                    begin = tick()
                                    value = _prior(g, *a, **kw)
                                    measure[_label + "_time"] += tick() - begin
                                    measure[_label + "_calls"] += 1
                                    return value

                                stack.enter_context(
                                    patch.object(unit, "deepcopy", copied)
                                )
                        s = tick()
                        if prof:
                            prof.enable()
                        field.run(base, block, 0, 26, "meter")
                        if prof:
                            prof.disable()
                        end = tick()
                    last = monitor()
                    raw = json.loads(
                        gzip.decompress((block / "0.json.gz").read_bytes())
                    )
                    require(
                        raw == [[i, *archives[i]] for i in range(0, 572, 26)],
                        "changed replay",
                    )
                    timing = json.loads((block / "0.json").read_bytes())
                    top = []
                    if prof:
                        for (path, line, name), (
                            primitive,
                            calls,
                            own,
                            cumulative,
                            parents,
                        ) in pstats.Stats(prof).stats.items():
                            if "/strength/adventure/" in path or Path(path).name in (
                                "copy.py",
                                "field.py",
                            ):
                                top.append(
                                    [
                                        Path(path).name,
                                        line,
                                        name,
                                        calls,
                                        own,
                                        cumulative,
                                    ]
                                )
                        top = sorted(top, key=lambda r: -r[4])[:40]
                    receipts.append(
                        dict(
                            arm=variant,
                            index=j,
                            total=end - mark,
                            work=timing["finished"] - timing["solve"],
                            fixed=s - mark,
                            check=timing["closed"] - timing["finished"],
                            controlled=measure,
                            functions=top,
                            temperature=[cooled, last],
                            cool=mark - wait,
                            proof=digest(raw),
                        )
                    )
                    (out / "review.json").write_bytes(
                        encode(dict(data=receipts, rankEligible=False))
                    )


if __name__ == "__main__":
    import lzma

    reference = json.loads(lzma.decompress(Path(sys.argv[3]).read_bytes()))["field"]
    monitor_trial(Path(sys.argv[1]), Path(sys.argv[2]), reference, Path(sys.argv[4]))
