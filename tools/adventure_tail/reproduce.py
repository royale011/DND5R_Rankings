"""Reproduce only the reviewed black-gate experiment in an empty external directory."""

import sys
from pathlib import Path

import gate_evidence as proof
import gates_compare as gates
import ledger

from strength.adventure.chain_catalog import require


def run(pool, scratch):
    require(scratch.is_absolute() and not scratch.exists(), "new absolute directory required")
    ledger.check_space(scratch, 1 << 30)
    gates.program(pool, scratch)
    for name in proof.MODES:
        positions = proof.IDS[::-1] if name == "reverse" else proof.IDS
        gates.run(pool, scratch, scratch / name, positions, name)
    proof.pack(scratch, scratch / "report")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
