"""An agreed change of meeting point departure time, never an initiative change."""

import gzip
import sys
from pathlib import Path

from strength.storage import ROOT

from . import cordon_trials as trial
from .chain_catalog import require
from .cove_eye_edition import install
from .validation import digest, encode, verify_bundle

seal = trial.edition.SEAL


def version(source):
    files = seal.files(trial.edition.actor(source))
    install(
        files,
        "workshop.mjs",
        [
            (
                "  const cornerHop=cast(",
                """  // Three assigned adjacent casting squares in the same visible 13 lane.
  // The same pair and landing marks as the already-consented ferry.
  let warnedAt=null;
  const crewReady=()=>south.every(local) && able('warlock') &&
    inventory.forActor('wizard').read().canSpeak&&!member('cleric').actor.dead&&
    member('warlock').actor.prepared.has('Dimension Door')&&
    member('warlock').actor.slots.slice(3).some(n=>n>0);
  const early=cast('relay-north','Dimension Door',o=>{
    const id=o.actorId;
    if(phase!=='segment'||!local(id)||!able(id))return [];
    if(id==='wizard'&&crewReady()&&warnedAt===null)return ['cleric'];
    if(id==='warlock'&&warnedAt!==null&&clock()-warnedAt<=6)return [id];
    return [];
  },ctx=>{
    const id=ctx.actorId, who=id==='wizard'?['wizard','cleric']:['warlock'];
    need(ctx.paid&&who.every(local)&&ctx.attempt.rank>=4,'missing agreed departure');
    return {ok:true,apply:true,effects:who.map(k=>doorMove(k,'11a'))};
  },ctx=>{
    // Successful visible departure, unlike a spell that was interrupted.
    if(ctx.actorId==='wizard')warnedAt=clock();
  });
  const cornerHop=cast(""",
            ),
            ("adapters:[evadeNorth,", "adapters:[early,evadeNorth,"),
        ],
    )
    return seal.seal(source.parent, files)


def driver(out):
    files = seal.files(trial.edition.driver(out).parent)
    install(
        files,
        "driver.mjs",
        [
            (
                "    if(pad==='11a'&&id==='wizard'&&q.evade){",
                """    if(pad==='13' && t.round<q.limit){
      const mage=id==='wizard' && prefix.response?.loss && m(id).actor.con!=='Wall of Force';
      const prompt=mage&&(q.returnAt==='call'||t.round>=3||stoppedHere(h.player.view(id).observation.visible));
      // The warlock's offer needs the witnessed local departure, not
      // information about the distant rogue, clock outcome or commander.
      if((prompt||id==='warlock')&&spend(find('relay-north'))){h.end();return;}
    }
    if(pad==='11a'&&id==='wizard'&&q.evade){""",
            )
        ],
    )
    return seal.seal(out, files) / "driver.mjs"


def run(base, work, out, n, plans):
    require(
        not out.exists() and all(not v.resolve().is_relative_to(ROOT.resolve()) for v in (base, work, out)),
        "external runs",
    )
    require(plans and set(plans) <= {"call", "last"} and len(set(plans)) == len(plans), "unknown strategy")
    out.mkdir()
    before = {trial.key(b["q"]): b for b in trial.inputs(work) if "loss" in trial.receipt(b)}
    program = driver(out)
    print("driver", program.parent.name, flush=True)
    for who, origin in trial.parent.entry.actors(base).items():
        for split, ancestor in ((True, trial.parent.entry.variant(origin)), (False, origin)):
            actor = version(ancestor)
            questions = [
                b["q"]
                for k, b in sorted(before.items())
                if k[0] == who and ("arrangement" in b["q"]) == split and b["q"]["gate"] != "two"
            ]
            if not questions:
                continue
            for plan in plans:
                qs = [
                    {**q, "pursuit": "search", "volley": "spells", "evade": True, "returnAt": plan}
                    for q in questions
                ]
                label = f"{who}-{int(split)}-{plan}"
                rows = trial.execute(program, actor, qs, n)
                for b in rows:
                    trial.verify(b, before[trial.key(b["q"])])
                (out / (label + ".json.gz")).write_bytes(gzip.compress(encode(rows), mtime=0))
                print(label, len(rows), digest(rows), flush=True)
            verify_bundle(actor, actor.name)
    verify_bundle(program.parent, program.parent.name)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]), int(sys.argv[4]), sys.argv[5:])
