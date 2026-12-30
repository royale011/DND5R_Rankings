"""Use only the previously executed ordinary-class versions in a fresh caller."""

import sys
from pathlib import Path

import ledger
import play

from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode


def register(work, base, days):
    for k in days:
        root = base / k
        info = ledger.save(work, k, root / "bank")
        (root / "binding.json").write_bytes(encode(info))


def execute(work, base, days):
    for k in days:
        root = base / k
        info = play.read(root / "binding.json")
        for m in ("fixed", "team"):
            folder = root / m
            ledger.resolve(work, k, root / "bank", info["entry"], folder, m)


if __name__ == "__main__":
    action = sys.argv[1]
    require(action in ("save", "replay"), "operation")
    (register if action == "save" else execute)(Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4:])
