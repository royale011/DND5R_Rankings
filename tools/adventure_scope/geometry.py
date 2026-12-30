"""Check each distinct movement transcript and compare the same people under both rulers."""

import sys
from pathlib import Path

import batch
import play
import reconcile

from strength.adventure import aftermath_audit as earlier
from strength.adventure import grid_policy
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode


def verify_move(mode, position, row):
    history = row["value"]["record"]
    geo = history["geo"]
    checks, steps = earlier.geometry("2A", mode, geo)
    grid_policy.consistent(
        len(history["travel"]) == len(geo["moves"]), "missing action"
    )
    for trace, movement in zip(history["travel"], geo["moves"], strict=True):
        grid_policy.consistent(
            trace[1:6] == movement[:5] and trace[6] == movement[7],
            "different displacement",
        )
    return [checks, steps, len(geo["moves"]), digest(geo)]


def run(j, dst):
    from strength.adventure.frontier_town_report import census

    data = reconcile.unpack(j / "2A-original.xz")
    seen = {}
    pairs = {}
    notes = []
    for r in data:
        i, card, key = r[:3]
        mode = "square" if i % 96 >= 48 else "alternating"
        if (mode, key) not in seen:
            path = batch.file(j / "town", i, card)
            row = play.data(path)
            require(
                row["id"] == key and row["value"]["q"]["mode"] == mode,
                "different recording",
            )
            try:
                facts = verify_move(mode, i, row)
            except grid_policy.RangeConflict as ex:
                facts = [str(ex)]
            actual = row["value"]["record"]
            first = actual["geo"]["moves"][0]
            sample = [first[:9], census(actual), actual["attacks"][:4]]
            seen[mode, key] = (facts, sample)
        q = (i // 96, i % 48, tuple(card))
        record = pairs.setdefault(q, {})
        require(mode not in record, "duplicate location")
        record[mode] = (key, seen[mode, key][0], r[5])
    board = {m: {q: p[m] for q, p in pairs.items()} for m in grid_policy.MODES}

    def confirm(mode, item, row):
        grid_policy.consistent(len(row[1]) == 4, str(row[1]))

    ref = grid_policy.choose(board, confirm)
    require(
        not ref["quarantined"],
        "remove failed ruler from the comparison; rerun the whole campaign",
    )
    require(len(pairs) == 3840, "missing pair")
    totals = {}
    for mode, items in board.items():
        totals[mode] = [sum(r[1][i] for r in items.values()) for i in range(3)]
    first = next(
        p for p in pairs.values() if p["square"][2][:2] != p["alternating"][2][:2]
    )
    for mode in grid_policy.MODES:
        sample = seen[mode, first[mode][0]][1]
        notes.append([mode, *sample])
    result = {
        "choice": ref,
        "units": len(seen),
        "pairs": len(pairs),
        "totals": totals,
        "example": notes,
        "measured": [[m, key, f[0]] for (m, key), f in sorted(seen.items())],
        "rankEligible": False,
    }
    dst.write_bytes(encode(result))
    print(len(seen), totals, ref, [(x[0], x[1]) for x in notes], flush=True)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
