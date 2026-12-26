"""One independently eligible relief operator per node after a known stoppage."""

import sys
from pathlib import Path

from . import handoff_door as door
from . import handoff_recover as heal


def driver():
    code = heal.script()
    code = code.replace(
        "const skilled=(kind==='key'||kind==='voice')&&name==='g31';",
        "const skilled=kind==='replace-wizard'||(kind==='key'||kind==='voice')&&name==='g31';",
    )
    code = code.replace(
        "if(!phase.stop&&kind!=='solo')",
        "if(!phase.stop&&!['solo','replace-wizard','replace-warlock'].includes(kind))",
    )
    code = code.replace(
        " return carries(p.view(W),key)&&!!current().own.state.hp;",
        """ const standing=carries(p.view(W),key)&&!!current().own.state.hp;
 if(!standing||kind.startsWith('replace-')||phase.stop!=='reassess')return standing;
 // After witnessing injury the group can propose a change of operator.
 // The replacement decides on their own HP, not the other member's exact HP.
 const next=id===W?A:W,vol=p.view(next);
 if(!vol.visible.people.some(t=>t.id===id&&t.conscious)||vol.visible.at!==current().visible.at||
    vol.own.state.hp<=Math.max(12,worst))return standing;
 return gateWork(p,name,'replace-'+id,record);""",
    )
    return code


def cases(root):
    # Freeze the affected branch using the old record. This filter never
    # enters the in-world decision or the numerator/denominator.
    import json

    from .handoff_gates import plans
    from .validation import digest

    for s in plans():
        old = json.loads((root / "2E" / (digest(s) + ".json")).read_bytes())
        if any(t["stop"] == "reassess" for t in old["phases"]):
            yield s


if __name__ == "__main__":
    root = Path(sys.argv[1])
    door.execute(
        root, int(sys.argv[2]), heal.build(root), driver(), "reserve", cases(root)
    )
