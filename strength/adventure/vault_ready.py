"""Match the three disclosure points with actual Shield use. Same policy at every door."""

import sys
from pathlib import Path

from . import rejoin
from . import vault_move as move
from . import vault_notice as notice
from . import vault_rise as alarm
from . import vault_shield as base
from .chain_catalog import require
from .continuity_edition import opened, seal
from .validation import digest


def build(root):
    p = root / "vault" / alarm.PARENT
    if not p.exists():
        p = base.build(root)
    require(p.name == alarm.PARENT, "different defenses")
    f = opened(p)
    notice.apply(f)
    move.apply(f)
    return seal(root / "vault", f)


def driver():
    return (
        base.driver()
        .replace("proposal:{shield:", "proposal:{notice:q.notice,shield:")
        .replace(
            " return {q,windows,",
            """ const news=r.history.filter(e=>e.kind==='barrier-notice');
 return {q,news,windows,""",
        )
    )


def cases(records):
    for q in notice.cases(records):
        yield q | {"shield": "hidden", "moveAid": True}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    p = build(root)
    print(p.name, digest(driver()), flush=True)
    rejoin.execute(
        root, int(sys.argv[2]), p, driver(), "ready", list(cases(rejoin.frozen()))
    )
