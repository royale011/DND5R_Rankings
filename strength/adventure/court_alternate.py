"""Preserve the actual rest and guard outcomes when a second operator is available."""

import sys
from pathlib import Path

from . import court_pause, handoff_backup, handoff_door, handoff_recover
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change


def driver():
    old = court_pause.driver()
    block = handoff_recover.script()
    policy = handoff_backup.driver()

    def gate(s):
        return s[s.index("function gateWork(") : s.index("function trial(q)")]

    require(gate(old) == gate(block), "changed operator policy")
    return old.replace(gate(block), gate(policy))


PARENT = "b0eb9c8415711a93f6ad5e8cce133089675d7ec777b5be8634c409cc59d7fdfd"


def files_at(parent):
    require(parent.name == PARENT, "different rest")
    files = opened(parent)
    # A written observation is reportable on its own. It does not arrive in
    # another actor's knowledge without the actual six-second conversation.
    change(
        files,
        "doomvault.mjs",
        [
            (
                "const facts=o.facts.filter(f=>['reportedClaim','black-gate-nature',",
                "const facts=o.facts.filter(f=>['reportedClaim','need-disruption','black-gate-nature',",
            )
        ],
    )
    return files


def build(root):
    return seal(root / "vault", files_at(court_pause.build(root)))


if __name__ == "__main__":
    root = Path(sys.argv[1])
    handoff_door.execute(
        root,
        int(sys.argv[2]),
        build(root),
        driver(),
        "alternate",
        court_pause.cases(root),
    )
