"""An inherited result refers to the same past, never to a live actor. Expand and audit separately."""

import gzip
import hashlib
import json
import sys
import time
from pathlib import Path

import ledger
import matrix
import play

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.storage import checksum


def restore(bank, index, request, i, mode, owner, day):
    guard, offset, size, h = index[i, owner]
    require(
        mode in ("fixed", "team")
        and owner in ledger.PAIR
        and mode not in guard["first"]
        and request["day"] == day
        and guard["case"] == digest(request),
        "divergence or changed request",
    )
    with (bank / (owner + ".bin")).open("rb") as f:
        f.seek(offset)
        record = f.read(size)
    require(hashlib.sha256(record).hexdigest() == h, "damaged source")
    row = json.loads(gzip.decompress(record))
    require(ledger.admit(row, owner, request, day) == guard, "unverified path")
    journal = row["journal"]
    # These two additional resources stay at their own initial, unused
    # amounts. They never become part of an earlier party member's state.
    n = 12 if day in ("3A", "4C") else 0
    journal.update(mode=mode, initial=n, remaining=n)
    ledger.validate(journal)
    return row


def batch(work, fast, day, mode, rows=None):
    rows = play.read(work / "catalog.json") if rows is None else rows
    source = fast / day
    out = source / mode
    old = source / "bank"
    plan = play.read(out / "route.json")
    pin = play.read(source / "binding.json")["entry"]
    stamp = ledger.key(work, rows, day)
    require(
        plan["key"] == stamp and plan["mode"] == mode and plan["rankEligible"] is False, "outdated"
    )
    index = ledger.load(work, day, old, pin, stamp)
    calls, refs = ledger.plan(rows, day, mode, index, tuple(plan["from"]))
    require(
        len(calls) == plan["actuallyRan"]
        and refs == plan["inherited"]
        and len(calls) + len(refs) == plan["total"],
        "incomplete schedule",
    )
    owners = {(i, m, d): src for i, m, d, src, h in refs}
    executed = play.read(out / "index.json")
    require(
        executed["timings"] == plan["trial"] and executed["rankEligible"] is False, "wrong batch"
    )
    hashes = {(i, m, d): h for i, m, d, h in executed["records"]}
    require(
        len(hashes) == len(executed["records"]) and sorted(hashes) == sorted(calls),
        "unbound receipt",
    )
    for i, m, die in matrix.tests(rows, day, mode):
        case = (i, m, die)
        if case in owners:
            src = owners[case]
            result = restore(old, index, rows[i], i, m, src, day)
        else:
            file = ledger.file(out, i, m, die)
            require(checksum(file) == hashes[case], "wrong fresh run")
            src = "full"
            result = play.data(file)
        yield i, m, die, src, result


def check(work, fast, day):
    # Reference files are not an input to selection or replay.
    for mode in ("fixed", "team"):
        out = []
        before = time.perf_counter()
        for i, m, f, origin, row in batch(work, fast, day, mode):
            other = play.data(ledger.file(work / ledger.PLACES[day] / m, i, m, f))
            require(encode(other) == encode(row), ("cache mismatch", day, m, i, f, origin))
            out.append([i, f, origin, ledger.identify(row), digest(row["journal"])])
        summary = {
            "verified": out,
            "rankEligible": False,
            "readAndCheck": time.perf_counter() - before,
        }
        (fast / day / mode / "matched.json").write_bytes(encode(summary))
        print(day, mode, len(out), round(summary["readAndCheck"], 3), flush=True)
    if day == "4C":
        for k in ("covered0", "covered1"):
            folder = work / k
            note = play.read(folder / "index.json")
            require(note["rankEligible"] is False, "wrong crossing")
            lines = []
            for i, f in note["order"]:
                curr = play.data(ledger.file(folder, i, "team", f))
                hit = curr.pop("hit")
                encounter = curr.pop("owner")
                baseline = play.data(ledger.file(work / "bridge/team", i, "team", f))
                require(encode(curr) == encode(baseline), ("wrong price continuation", i, f))
                lines.append([i, f, hit, encounter, ledger.identify(curr), digest(curr["journal"])])
            require(sum(x[2] for x in lines) == note["shared"], "lost continuation")
            (folder / "matched.json").write_bytes(encode(lines))
            print(k, len(lines), flush=True)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    for day in sys.argv[2:]:
        check(root, root / "fast", day)
