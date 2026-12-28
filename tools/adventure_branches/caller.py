"""Single incoming branch. Do not bill a new character for a stored replacement party."""

import sys
import time
from pathlib import Path

import ledger
import matrix
import play
import resolve

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode


def trial(work, pool, day, out, reverse, direct):
    ledger.check_space(out)
    t = time.perf_counter()
    all_rows = play.read(work / "catalog.json")
    targets = [
        x
        for x in matrix.tests(all_rows, day, "team")
        if not all_rows[x[0]]["request"].get("control")
    ]
    if reverse:
        targets.reverse()
    bank = pool / day / "bank"
    todo = []
    copied = {}
    if direct:
        todo = targets
    else:
        expected = ledger.key(work, all_rows, day)
        pin = play.read(pool / day / "binding.json")["entry"]
        idx = ledger.load(work, day, bank, pin, expected)
        run, refs = ledger.plan(all_rows, day, "team", idx, ledger.PAIR)
        reference = {(i, m, f): s for i, m, f, s, h in refs}
        for member in targets:
            if member in reference:
                copied[member] = reference[member]
            else:
                require(member in run, "unbound job")
                todo.append(member)
    play.exercise(work, out, todo)
    active = time.perf_counter()
    trace = []
    for i, m, f in targets:
        origin = copied.get((i, m, f))
        if origin:
            row = resolve.restore(bank, idx, all_rows[i], i, m, origin, day)
        else:
            row = play.data(ledger.file(out, i, m, f))
        trace.append([i, f, origin or "full", ledger.identify(row), digest(row["journal"])])
    elapsed = time.perf_counter() - t
    result = {
        "rankEligible": False,
        "direct": direct,
        "reverse": reverse,
        "seconds": elapsed,
        "clock": active - t,
        "trace": trace,
        "ran": len(todo),
    }
    (out / "timing.json").write_bytes(encode(result))
    print(day, reverse, direct, len(targets), len(todo), round(elapsed, 3), flush=True)
    return sorted([i, f, h, m] for i, f, _, h, m in trace)


def run(work, pool, folder):
    for day in ("2A", "3A"):
        first = None
        for i, direct in enumerate((True, False, False, True)):
            outcome = trial(work, pool, day, folder / day / str(i), i >= 2, direct)
            if first is None:
                first = outcome
            require(first == outcome, "changed party result")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]))
