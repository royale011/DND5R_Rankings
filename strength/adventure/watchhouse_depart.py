"""Finality is checked by the original observer. Open routes retain undecided freedom."""

import sys
from pathlib import Path

from . import watchhouse_batch as batch
from . import watchhouse_gate as ledger
from . import watchhouse_street as street
from .support_gate import receipt
from .validation import digest


def routes(cards):
    for key, name, v, x, q in batch.trials(cards, ("relief", "cure")):
        if not x["reached"] or (name == "cure" and not x["heals"]):
            continue
        seed, n, mode, _ = key
        for p in street.MODES if name == "relief" else ("lane",):
            r = street.play(seed, n, mode == "alternating", x, cards["Ranger"], p)
            yield key, name, x, r, {s: street.extend(b, r) for s, b in q.items()}


def live(root, workers, only=None):
    batch.prepare(root, workers)
    queue = {"grasp": {}, "none": {}}
    for key, name, x, r, qs in routes(batch.party()):
        # Open contacts are not resolved by waiting out the clock.
        if r["stop"] != "clear" or only and key[3] != only:
            continue
        for q in qs.values():
            queue[key[-1]][digest(q)] = q
    for plan, packets in queue.items():
        yes = plan == "grasp"
        code = ledger.build(root, yes)
        receipt.execute(
            root,
            workers,
            code,
            "street-" + plan,
            ledger.driver(yes),
            list(packets.values()),
        )


if __name__ == "__main__":
    live(
        Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else None
    )
