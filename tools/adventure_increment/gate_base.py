"""Generate the current XMM sealed reference with no archived answers."""

from pathlib import Path
import sys
from strength.adventure import (
    gate_choice,
    gate_witness,
    gate_recovery,
    gate_versions,
    mission_registry,
)
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode


def make(root):
    require(
        not root.exists() and root.resolve().is_relative_to("/tmp"), "fresh scratch"
    )
    root.mkdir()
    cohort = gate_versions.issue(root)
    units = {}
    for name in ("cleric", "reference"):
        updated = gate_versions.patch(cohort[name], root, name, "XMM")
        continuation = gate_witness.wait(gate_recovery.branch(updated, root), root)
        units[name] = gate_choice.adapt(root, continuation, "assist").name
    (root / "entry.mjs").write_text(gate_choice.script())
    record = dict(target=mission_registry.current(3, "1E").signature, units=units)
    (root / "bindings.json").write_bytes(encode(record))
    print(units)


if __name__ == "__main__":
    make(Path(sys.argv[1]))
