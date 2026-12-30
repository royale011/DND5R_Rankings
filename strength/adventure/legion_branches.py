"""Exhaust the local outcomes of the second g31 check, not the rest of the day."""

import sys
from collections import Counter
from pathlib import Path

from . import legion_gate as gate
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

PARENT = "12b8355c125f1d2f794939a04e26ff9a4ed4e8d8486d7686e1b4bea339aca408"


def mass(operator):
    require(operator in ("retry", "relay"), "unsupported skill")
    modifier = 9 if operator == "retry" else 4
    by_loss = Counter()
    for first in range(1, 21):
        for second in range(1, 21):
            if max(first, second) + modifier >= 15:
                by_loss[0] += 36
            else:
                for a in range(1, 7):
                    for b in range(1, 7):
                        by_loss[a + b] += 1
    require(sum(by_loss.values()) == 14400, "missing outcome")
    return by_loss


def build(root):
    path = root / "vault" / PARENT
    if not path.exists():
        path = gate.build(root)
    require(path.name == PARENT, "changed transfer")
    f = opened(path)
    # The decision sees neither the chosen die branch nor an oracle of the next actor.
    # These faces are representatives. Play beyond this roll is independent of them
    # given success, or given failure and the exact force damage taken.
    change(
        f,
        "doomvault.mjs",
        [
            (
                "  function shot(gate,stage,n,faces){",
                """  function shot(gate,stage,n,faces){
    if(gate==='g31'&&attempts.get(gate)===2){
      const loss=proposal.forceCase;
      need(Number.isInteger(loss)&&loss>=2&&loss<=12,'invalid force case');
      if(stage==='arcana'&&faces===20)return 1;
      need(stage==='force'&&faces===6,'unreviewed branch');
      const left=Math.min(6,loss-1);
      return n===0?left:loss-left;
    }""",
            )
        ],
    )
    return seal(root / "vault", f)


def driver():
    old = gate.driver()
    require(
        old.count("proposal:{aim:") == 1 and old.count("return {q,cure,") == 1,
        "projection",
    )
    return old.replace(
        "proposal:{aim:", "proposal:{forceCase:q.forceCase,aim:"
    ).replace(
        "return {q,cure,",
        """const reaction=r.damage.filter(h=>h.type==='force'&&h.at>=start.at&&[A,W].includes(h.id));
 return {q,reaction,cure,""",
    )


def cases(folder):
    for q in gate.cases(folder):
        if q["recovery"] in ("relay", "retry"):
            for loss in range(2, 13):
                yield q | {"forceCase": loss}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    code = build(root)
    print(code.name, digest(driver()), flush=True)
    gate.handoff_door.execute(
        root,
        int(sys.argv[2]),
        code,
        driver(),
        "force",
        cases(Path(sys.argv[3]) if len(sys.argv) > 3 else gate.prior.PUBLIC),
    )
