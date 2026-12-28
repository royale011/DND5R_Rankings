"""Compare one level worker per card to a first-free physical queue, with optional sign checks."""

import lzma
import sys
from pathlib import Path

import budget_score as sc
import live_budget as live
import play_budget as p
from hot import Pool

from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode


def measure(bench, plans, curves, bank, origins, ids, out, tag, reverse=False):
    if reverse:
        tag += "-reversed"
    a = bench / f"anchors-{tag}.xz"
    a.write_bytes(
        lzma.compress(
            encode(
                {
                    "rows": [
                        [i, l, r, p.digest(v), v]
                        for (i, l, r), v in bank.items()
                        if i >= 97
                    ],
                    "rankEligible": False,
                }
            )
        )
    )
    runs = []
    for code in list(reversed(ids)) if reverse else ids:
        model = next(v for v in plans if v.code == code)
        methods = ["exact", "risk"] if code % 2 == 0 else ["risk", "exact"]
        if reverse:
            methods.reverse()
        for mode in methods:
            folder = bench / f"queue-{tag}-{code}-{mode}"
            if not folder.exists():
                pool = Pool(16, dynamic=True)
                try:
                    r = live.measure(
                        origins, model, curves, a, folder, mode, 16, pool=pool
                    )
                except BaseException:
                    pool.close()
                    raise
            else:
                import json

                r = json.loads((folder / "receipt.json").read_bytes())
            require(
                r["policy"] == mode and r["identity"] == model.name, "mismatched packet"
            )
            live.check(r, model, curves, bank, folder)
            runs.append(r)
            print(code, mode, round(r["wall"], 3), r["levels"], r["draws"], flush=True)
    (out / ("reverse.json" if reverse else "confirm.json")).write_bytes(encode(runs))


if __name__ == "__main__":
    work, cards, account, out = map(Path, sys.argv[1:5])
    if "follow" not in sys.argv[5:]:
        plans, curves = sc.basis(account)
        bank = sc.raw_index(p.data(work / "full/blocks.xz"))
        measure(
            work,
            plans,
            curves,
            bank,
            p.public(cards),
            [3, 6, 7, 11],
            out,
            "main",
            reverse="reverse" in sys.argv[5:],
        )
    else:
        from withheld import dataset

        plans, curves, bank, _ = dataset(cards, work, account, True)
        measure(
            work,
            plans,
            curves,
            bank,
            p.public(cards),
            [2, 3, 5, 10],
            out,
            "other",
            reverse="reverse" in sys.argv[5:],
        )
