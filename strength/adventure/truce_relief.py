"""Another speaker must still have an action. Compare the two printed departure windows."""

import sys
from pathlib import Path

from . import handoff_door, terms
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change

PARENT = "a9d2a6703d256ceaa883c70776fc3586ecb150e0f77eae0e0855450a8d2fc4c4"


def files_at(parent):
    require(parent.name == PARENT, "unmatched truce")
    files = opened(parent)
    change(
        files,
        "doomvault_approach.mjs",
        [
            (
                "if(!here()||labAt===null||clock()<labAt+6)return;",
                "if(!here()||labAt===null||clock()<labAt+(opt.second?12:6))return;",
            ),
            (
                "    paralyzed:paralyzed.has(id),phaiaOffer:",
                "    askMade:area(id)==='31'&&!!answer,paralyzed:paralyzed.has(id),phaiaOffer:",
            ),
        ],
    )
    change(
        files,
        "doomvault_approach_policy.mjs",
        [
            ("  const face='warlock';", "  let face='warlock';"),
            (
                "    if(id===face)return v.attempts.find(is('offer-terms'))??null;",
                """    if(['warlock','rogue'].includes(id)&&!v.visible.askMade){
      const d=v.attempts.find(is('offer-terms'));
      if(d){face=id;return d;}
    }""",
            ),
            (
                "  // Honouring the offer",
                """  // If neither could speak on arrival, try at the next actual slot.
  // No second request, including after a refusal by the same target.
  if(arrived&&!p.view('wizard').visible.askMade&&!p.view('wizard').visible.laboratoryCeasefire){
    for(const id of ['warlock','rogue']){
      if(p.view('wizard').visible.askMade||p.view('wizard').visible.laboratoryCeasefire)break;
      p.turn(id,v=>propose(id,v));
      if(p.view(id).visible.phaiaOffer)p.listen(id);
    }
  }
  // Honouring the offer""",
            ),
        ],
    )
    return files


def build(root):
    parent = terms.build(root)
    return seal(root / "vault", files_at(parent))


def driver():
    raw = terms.driver()
    require(raw.count("proposal:{strict:") == 1, "unknown settings")
    return (
        raw.replace(
            "proposal:{strict:", "proposal:{second:q.response==='second',strict:"
        )
        .replace(
            "const knowledge=Object.fromEntries(['wizard','warlock']",
            "const knowledge=Object.fromEntries(['wizard','warlock','rogue']",
        )
        .replace(
            "return {q,decision,activity,",
            """const first=terms[0]?.[0]??Infinity;
 const entry=audit.filter(e=>e.type==='completion'&&['wizard','cleric','warlock','rogue'].includes(e.actorId)&&e.at>=first&&e.at<first+18)
        .map(e=>[e.at,e.actorId,e.adapterId,e.channel,e.declaration?.to??null]);
 return {q,entry,decision,activity,""",
        )
    )


def cases(response):
    require(response in ("first", "second"), "unsupported time")
    for q in terms.registered("assured"):
        yield q | dict(response=response)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    handoff_door.execute(
        root,
        int(sys.argv[2]),
        build(root),
        driver(),
        "relief",
        [q for label in ("first", "second") for q in cases(label)],
    )
