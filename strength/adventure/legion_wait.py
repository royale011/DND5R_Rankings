"""If the previous key holder just acted, spend one round together before opening."""

import sys
from pathlib import Path

from . import legion_branches as branch
from . import legion_gate as gate
from .chain_catalog import require
from .validation import digest


def driver(force):
    base = (branch if force else gate).driver()
    marker = "else if(!returnToOutpost(p))stop='outpost';"
    require(base.count(marker) == 1, "wrong return")
    return base.replace(marker, """else if(!together())stop='outpost';""").replace(
        " const phases=[];",
        """ const phases=[];
 function together(){
   const change=phases[0].audit;
   if(change?.taken&&change.choice==='relay'&&change.exit.holds&&change.exit.at===p.view(W).now){
     change.regroup=p.view(W).now;
     p.waitRound();
   }
   return returnToOutpost(p);
 }""",
    )


def cases(folder):
    for q in gate.cases(folder):
        if q["recovery"] == "relay":
            yield q | {"pace": "together"}
            for loss in range(2, 13):
                yield q | {"pace": "together", "forceCase": loss}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    folder = Path(sys.argv[3]) if len(sys.argv) > 3 else gate.prior.PUBLIC
    rows = list(cases(folder))
    for force, tag in [(False, "together"), (True, "joint")]:
        code = (branch if force else gate).build(root)
        script = driver(force)
        print(code.name, digest(script), flush=True)
        gate.handoff_door.execute(
            root,
            int(sys.argv[2]),
            code,
            script,
            tag,
            [q for q in rows if ("forceCase" in q) == force],
        )
