"""Reprice only from the first possible reassignment. Address the post-offer dice by event."""

import json
import sys
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import relief_cave_report as checks
from . import relief_fungi as base
from .chain_catalog import require
from .live_pilot import encode, sha
from .validation import digest

PLANS = ("prior", "once", "step")
STREAM = """  // Use neither the treatment nor a score in a random address.
  let offered=false;
  const slots=new Map();
  function keyed(fallback,label) {
    if(!offered)return fallback;
    const kind=JSON.stringify([seed,frame.boundary.round,frame.boundary.index,label]);
    const n=slots.get(kind)??0;
    slots.set(kind,n+1);
    const ticket=createHash('sha256').update(kind+'/'+n).digest().readUInt32LE(0);
    return new Dice(ticket);
  }
"""


def variant(source, out, once):
    sim = base.sim
    body = sim.aftermath_edition.files(source)
    start = "const accept=take(proposal,assignmentPolicy);"
    fire = "day.r.die(6))])}"
    body[sim.TURNS] = body[sim.TURNS].replace(fire.encode(), b"keyed(day.r,'hot').die(6))])}")
    base.install(
        body,
        sim.TURNS,
        [
            ("import {Dice}", "import {createHash} from 'node:crypto';\nimport {Dice}"),
            ("  const assignment=new Map();", STREAM + "  const assignment=new Map();"),
            (
                start,
                ("const accept=!offered;" if once else start)
                + "offered=true;day.reliefDeath=i=>keyed(day.rd[i],'death/'+i);",
            ),
            (
                "automaticFailure?null:day.r.die(20)",
                "automaticFailure?null:keyed(day.r,'save/'+t.id+'/'+ability).die(20)",
            ),
            (
                "roster[t.i],day.rd[t.i],parts,critical",
                "roster[t.i],keyed(day.rd[t.i],'wound/'+t.i),parts,critical",
            ),
            ("targets.length?day.r.die(8)", "targets.length?keyed(day.r,'burst/'+r.id).die(8)"),
            ("face=day.r.die(6)", "face=keyed(day.r,'recharge').die(6)"),
            ("const raw=day.r.die(8);", "const raw=keyed(day.r,'breath').die(8);"),
            (
                "const a=day.party[t.i],face=day.r.die(20)",
                "const attack=keyed(day.r,label+'/attack'),damageDie=keyed(day.r,label+'/damage');const a=day.party[t.i],face=attack.die(20)",
            ),
            ("second=edge?day.r.die(20)", "second=edge?attack.die(20)"),
            ("day.r.sum(n,4)", "damageDie.sum(n,4)"),
            ("day.r.sum(n,6)", "damageDie.sum(n,6)"),
            ("die=day.rd[i],t=active()", "die=keyed(day.rd[i],'weapon'),t=active()"),
            ("die=day.rd[i],name=d.spell", "die=keyed(day.rd[i],'cast/'+d.spell),name=d.spell"),
            ("die=day.rd[i];", "die=keyed(day.rd[i],'weapon');"),
        ],
    )
    require(
        body[sim.TURNS].count(b"keyed(day.r,'hot')") == 2 and b"day.r.die(" not in body[sim.TURNS],
        "shared hazard",
    )
    base.install(
        body,
        sim.COMBAT,
        [("a.deathSave(day.rd[index])", "a.deathSave(day.reliefDeath?day.reliefDeath(index):day.rd[index])")],
    )
    inner = sim.RUNTIME + "function-engine.json"
    stamp = json.loads(body[inner])
    stamp[sim.COMBAT[len(sim.RUNTIME) :]] = sha(body[sim.COMBAT])
    body[inner] = encode(stamp)
    child = base.seal(out, body)
    sim.field_edition.verify(child)
    return child.name


def script():
    code = (base.HERE / "relief_driver.mjs").read_text().split("function trial(i, foe)")[0]
    require("function play(c, foe, plan)" in code, "unexpected cave driver")
    return (
        code
        + """
const selected=JSON.parse(readFileSync(resolve(root,'costs.json')));
const file=resolve(root,'dice-'+part+'.jsonl');
writeFileSync(file,'',{flag:'wx'});
for(let k=part;k<selected.length;k+=n){
 const [i,foe,before]=selected[k];
 const row={i,foe,outcomes:{}};
 for(const plan of ['prior','once','step']){
   const {first,data}=play(records[i],foe,plan);
   assert.deepEqual(first,before);
   if(plan==='once')assert.equal(data.accepted,1);
   row.outcomes[plan]=data;
 }
 appendFileSync(file,JSON.stringify(row)+'\\n');
}
"""
    )


def prepare(folder, work):
    require(
        not work.resolve().is_relative_to(ROOT) and not folder.resolve().is_relative_to(ROOT), "external only"
    )
    work.mkdir()
    prior, raw = checks.read_rows(folder)
    variants = {
        k: {tag: variant(folder / v["step" if tag == "once" else tag], work, tag == "once") for tag in PLANS}
        for k, v in prior.items()
    }
    data = [(c["i"], c["foe"], c["first"]) for c in raw if c["first"]]
    (work / "cases.json").write_bytes(encode({"paths": variants, "records": base.sim.inputs()}))
    (work / "costs.json").write_bytes(encode(data))
    (work / "run.mjs").write_text(script())
    print(len(data), digest(data), flush=True)


def run(path, n):
    jobs = [
        Job(
            str(i),
            ("node", "--v8-pool-size=1", str(path / "run.mjs"), str(path), str(i), str(n)),
            timeout=3600,
        )
        for i in range(n)
    ]
    for j in run_jobs(jobs, n):
        require(not j.exitcode, str(j.stderr[-750:]))


if __name__ == "__main__":
    prepare(Path(sys.argv[1]), Path(sys.argv[2]))
    run(Path(sys.argv[2]), int(sys.argv[3]))
