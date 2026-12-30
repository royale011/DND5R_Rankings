"""A source-qualified alternative only. Never modify the sealed B6 or the unassisted branch."""

import json
import shutil
import sys
import tempfile
from hashlib import sha256
from pathlib import Path

from strength.adventure import field_edition, seagrow_check
from strength.adventure.departure.routine_runner import load, save
from strength.adventure.field_profiles import require
from strength.adventure.live_pilot import ROOT, encode, sha, tree
from strength.physical_workers import Job, run_jobs

HERE = Path(__file__).parent
LOC = "/1/entries/4/entries/7/entries/3"


def assemble(parent, root):
    field_edition.verify(parent)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        dest = Path(tmp) / "new"
        shutil.copytree(parent, dest)
        (dest / "manifest.json").unlink()
        folder = dest / "adventure"
        spec = folder / "fungi-binding.json"
        data = json.loads(spec.read_bytes())
        ref = "5etools-src/data/adventure/adventure-dosi.json#/adventureData/0/data" + LOC
        data["refs"]["island rescue"] = dict(ref=ref, sha256=seagrow_check.PINS[LOC])
        data["priorEdition"] = parent.name
        data["templeProcedure"] = sha(Path(__file__).read_bytes())
        spec.write_bytes(encode(data))
        script = folder / "fungi.mjs"
        s = script.read_text()

        def change(a, b):
            nonlocal s
            require(s.count(a) == 1, "unreviewed Seagrow seam: " + a)
            s = s.replace(a, b)

        change(
            "  const zones=[",
            """  // These edges are only for the authored rescue. Never player movement.
  for(const from of ['b6','vent'])edges.push({id:from+'>dragons-rest',from,to:'dragons-rest',sourceRef:ref('island rescue')});
  const zones=[""",
        )
        change(
            "const localWalks=o=>edges.filter(e=>",
            "const localWalks=o=>edges.filter(e=>e.sourceRef!==ref('island rescue')&&",
        )
        change(
            "  function record(to,by,rows,sourceRef,ctx){",
            """  let rescuedAt=null;
  const eligible=()=>rescuedAt===null&&!s.nativeActive&&registry.state().verifiedFinish&&registry.state().active.length>0&&
      ids.every(id=>actor(id).stable&&!actor(id).dead&&actor(id).hp===0&&['b6','vent'].includes(at(id)));
  world('temple-rescue','island rescue',ctx=>{
    if(!eligible())return refused('not an eligible defeated party');
    return apply(ids.map(id=>transfer(at(id),'dragons-rest',id,ctx.positions)),null,
       [{sourceRef:ref('island rescue'),scope:'unconscious party only, no gear recovery'}]);
  },ctx=>{rescuedAt=ctx.now;});
  function rescue(){
    need(eligible()&&!wakes.size,'ineligible temple rescue');
    // Thirty minutes is a project condition. No slot, time or HP is reset.
    const origin=clock();
    schedule('temple-rescue',origin+1800,'island rescue');
    for(const id of ids){
      const hours=new Dice(seed^0x35b2ce7f^Math.imul(ids.indexOf(id)+1,0x6e624eb7)).die(4);
      const when=origin+hours*HOUR;
      wakes.set(id,when);
      schedule('stable-return',when,'stable return',{id,hours,origin});
    }
    wait(origin+1800);
    need(rescuedAt===clock()&&group('dragons-rest'),'rescue did not move the whole team');
    while(ids.some(id=>!nowAble(id))){
      const next=Math.min(...ids.filter(id=>!nowAble(id)).map(id=>wakes.get(id)));
      need(next>clock(),'failed temple wake');
      wait(next);
    }
    return {origin,rescuedAt,ready:clock()};
  }
  function record(to,by,rows,sourceRef,ctx){""",
        )
        change(
            "if(!clearRoom()||!['b6','vent'].includes(at(id))||a.dead||!a.stable||a.hp!==0)return accepted();",
            "if(!((rescuedAt!==null&&at(id)==='dragons-rest')||(clearRoom()&&['b6','vent'].includes(at(id))))||a.dead||!a.stable||a.hp!==0)return accepted();",
        )
        change("referee:Object.freeze({registry})", "referee:Object.freeze({registry,rescue,eligible})")
        script.write_text(s)
        manifest = encode(tree(dest))
        out = root / sha(manifest)
        (dest / "manifest.json").write_bytes(manifest)
        dest.rename(out)
        field_edition.verify(out)
        field_edition.verify(parent)
        return out


def run(base, workers):
    require(not base.is_relative_to(ROOT), "external scratch only")
    raw = load(base / "contact/contact.json.gz")
    source = load(seagrow_check.INPUT)
    require(raw["inputs"] == sha(seagrow_check.INPUT.read_bytes()), "unmatched study")
    seagrow_check.classify(raw["results"])
    eligible = [z for z in raw["results"] if z["terminal"]]
    require(len(eligible) == 49, "review changed entry group")
    require(json.loads((base / "folders.json").read_bytes()) == source["parents"], "foreign base")
    root = base / "temple"
    root.mkdir()
    parents = {k: assemble(base / n, root).name for k, n in source["parents"].items()}
    controls = []
    for predicate in (
        lambda r: r["first"] is not None and r["back"] is not None and r["delivery"] is not None,
        lambda r: r["dead"] and r["first"] is not None,
        lambda r: r["unresolved"],
    ):
        controls.append(next(x for x in raw["results"] if predicate(x) and not x["terminal"]))
    script = HERE / "temple_return.mjs"
    design = dict(
        parents=parents,
        cases=eligible + controls,
        rankEligible=False,
        source=seagrow_check.PINS[LOC],
        script=sha(script.read_bytes()),
    )
    (root / "targets.json").write_bytes(encode(design))
    tasks = [
        Job(str(i), ("node", "--v8-pool-size=1", str(script), str(root), str(i), str(workers)), timeout=600)
        for i in range(workers)
    ]
    for r in run_jobs(tasks, workers):
        require(
            not r.error and not r.exitcode and not r.timed_out,
            str((r.key, r.error, r.stderr.decode(errors="replace")[-790:])),
        )
    rows = sorted(
        [r for i in range(workers) for r in json.loads((root / f"party-{i}.json").read_bytes())],
        key=lambda r: (r["index"], r["mode"]),
    )
    require(
        len({(r["index"], r["mode"]) for r in rows}) == len(rows) == 49 * 4 + 3, "partial rescue replay"
    )
    save(root / "temple.json.gz", dict(**design, results=rows))
    return rows


if __name__ == "__main__":
    print(len(run(Path(sys.argv[1]).resolve(), int(sys.argv[2]))))
