"""One paid alternative at a time, on the exact same watch with a sheltered cleric."""

import json
import sys
from pathlib import Path

from . import refuge_trial as camp
from . import rejoin
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

PARENT = "0081136f5a16f9364bcf209b535e6af19349145d95ee2f4dd212f06ad1dadbca"
OPTIONS = ("bed-rest", "no-guardians", "no-gate-aid", "no-healing")


def build(root):
    b = root / "vault" / PARENT
    if not b.exists():
        b = camp.build(root)
    require(b.name == PARENT, "moved comparison")
    f = opened(b)
    # Suppress only the tested decision after the original contact. Keep the
    # actual profile, spell ownership and slot alternatives in the same engine.
    change(
        f,
        camp.DAY,
        [
            (
                "      // A legal healing target",
                """      if(clock()>=14412&&o.actorId==='cleric'&&
        (proposal.variant==='no-gate-aid'&&spell==='Dispel Magic'||
         proposal.variant==='no-healing'&&spell!=='Dispel Magic'))return [];
      // A legal healing target""",
            ),
            (
                "  adapters.push(mutation('short-rest',ref('Short Rest'),{",
                """
  const studyRest=id=>id==='cleric'&&proposal.variant==='bed-rest'&&at(id)==='area31'&&
    full.view(id).laboratoryCeasefire&&clock()>=14412&&!full.view(id).enemies.some(e=>!e.down)&&
    !restReceipts.some(r=>r.actorId===id);
  function beginStudyRest(){
    const id='cleric',d=session.view(id).attempts.find(x=>x.adapterId==='short-rest');
    if(!d||!studyRest(id))return false;
    const [q]=session.quotes(id,d);
    if(!q||q.duration!==3600)return false;
    const a=body(id),before={hp:a.hp,hd:a.hd,point:at(id),slot:a.slots.slice()};
    session.start(q);reconcile();
    notes('ward-bed-rest',{actor:id,...before});return true;
  }
  adapters.push(mutation('short-rest',ref('Short Rest'),{""",
            ),
            (
                "!turnLease&&!resting(o.actorId)&&(['gatehouse','area33']",
                "!turnLease&&!resting(o.actorId)&&(studyRest(o.actorId)||['gatehouse','area33']",
            ),
            (
                "restReceipts.push(r.event);const interval=",
                """if(req.actorId==='cleric'){
        const a=body(req.actorId);notes('ward-rest-finished',{actor:req.actorId,hp:a.hp,hd:a.hd,point:at(req.actorId),slot:a.slots.slice()});
      }
      restReceipts.push(r.event);const interval=""",
            ),
            (
                "const player=Object.freeze({listen,",
                "const player=Object.freeze({beginStudyRest,listen,",
            ),
        ],
    )
    change(
        f,
        camp.ROOM,
        [
            (
                "if(!visit||!['ending','onset'].includes(group.tactic)",
                "if(opt.variant==='no-guardians'||!visit||!['ending','onset'].includes(group.tactic)",
            )
        ],
    )
    # Plan the rest before splitting. A failed search consumes the same
    # elapsed time, and no benefit is granted before the completion receipt.
    text = f[camp.POLICY].decode()
    a = text.index("function testimony(p,options,leader,crew){")
    j = text.index("    if(!march(p,['area31','survey-north'],[id])", a)
    f[camp.POLICY] = (
        text[:j]
        + """
    if(options.variant==='bed-rest'){
      if(!p.beginStudyRest())return 'no safe rest';
      options.check('resting while searching');
    }
"""
        + text[j:]
    ).encode()
    return seal(root / "vault", f)


def driver():
    return (
        camp.driver()
        .replace("proposal:{refuge:", "proposal:{variant:q.variant,refuge:")
        .replace("const settings={refuge:", "const settings={variant:q.variant,refuge:")
    )


def cases(root, inputs):
    for q in camp.cases(inputs):
        if q["refuge"] != "lab":
            continue
        old = json.loads((root / "refuge" / (digest(q) + ".json")).read_bytes())
        if (
            not any(e["kind"] == "fog-open" for e in old["fog"])
            or old["stop"] == "await response"
        ):
            continue
        for option in OPTIONS:
            yield q | {"variant": option}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    b = build(root)
    print(b.name, digest(driver()), flush=True)
    rejoin.execute(
        root,
        int(sys.argv[2]),
        b,
        driver(),
        "resources",
        list(cases(root, rejoin.frozen())),
    )
