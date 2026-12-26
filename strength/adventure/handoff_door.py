"""A white gate can be held at either rim. No changes to the opponents' original pursuits."""

import json
import sys
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import handoff_gates, handoff_recover
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode


def build(root):
    p = handoff_recover.build(root)
    files = opened(p)
    rule = read("actions.json", "/action/9")
    require(rule["name"] == "Disengage" and rule["source"] == "XPHB", "Disengage")
    files["crossing.json"] = encode(rule)
    change(
        files,
        "doomvault.mjs",
        [
            (
                "  ordinary('cross-white',",
                """  ordinary('2e-disengage','5etools-src/data/actions.json#/action/9',
    o=>at(o.actorId)==='white35-rim'&&channel(o.actorId,'main')?[{}]:[],()=>yes(),
    ctx=>notes('cover-crossing',{actor:ctx.actorId,turn:current(ctx.actorId).id}));
  ordinary('cross-white',""",
            )
        ],
    )
    f = "doomvault_approach_policy.mjs"
    raw = files[f].decode()
    lo = raw.index("  if(where(p,'wizard')!=='white35-rim'")
    hi = raw.index("  if(!march(p,['white32-rim'", lo)
    change(
        files,
        f,
        [
            (
                "export function reachCourt(p,{linger=false}={})",
                "export function reachCourt(p,{linger=false,post='near'}={})",
            ),
            (
                raw[lo:hi],
                """  // Applying the key is free in this projection. Move 10 feet during
  // that turn, or keep contact from the near rim through the next turn.
  if(where(p,'wizard')!=='white35-rim')return 'white gate permission';
  function act(id,apply,pass){
    let used=false;
    p.turn(id,v=>{
      if(v.visible.at!=='white35-rim')return null;
      const get=(name,fields={})=>v.attempts.find(is(name,fields));
      if(apply){
        const open=get('apply-key',{gate:'white35/32',key});
        if(open){apply=false;return open;}
        return null;
      }
      if(!pass)return null;
      if(!used){
        const d=get('2e-disengage');
        if(!d)return null;
        used=true;return d;
      }
      return get('cross-white',{gate:'white35/32'})??null;
    });
    return pass?where(p,id)==='white32-rim':!apply;
  }
  if(!act('wizard',true,post==='far'))return 'white gate permission';
  for(const id of others){
    if(id==='wizard'&&post==='far')continue;
    if(!act(id,false,true))return 'white gate crossing';
  }
""",
            ),
        ],
    )
    return seal(root / "vault", files)


def driver():
    code = handoff_recover.script()
    return code.replace(
        "let stop=reachLaboratory(p);", "let stop=reachLaboratory(p,{post:q.post});"
    ).replace(
        "return {q,start,phases,stop,",
        """const line=audit.filter(e=>e.type==='completion'&&['2e-disengage','apply-key','cross-white'].includes(e.adapterId))
       .map(e=>[e.at,e.actorId,e.adapterId,e.channel,e.changes?.find(c=>c.id===e.actorId)?.at??null]);
 const approach=audit.filter(e=>e.type==='completion'&&e.declaration?.to==='white35-rim'&&['wizard','cleric','rogue','warlock'].includes(e.actorId));
 const cut=audit.indexOf(approach.at(-1));
 const earlier={events:cut<0?null:hash(audit.slice(0,cut+1)),arrivals:approach.map(e=>[e.at,e.actorId])};
 const foe=r.history.filter(h=>h.kind==='guard-action'&&h.actor==='troll35').map(e=>[e.at,e.target]);
 const problem=r.coverage.gaps.some(g=>g.reason?.includes('Unstable zero-HP'));
 return {q,start,phases,stop,line,earlier,foe,problem,""",
    )


def plans():
    for t in handoff_gates.plans():
        if t["kind"] == "guide":
            for post in ("near", "far"):
                yield t | dict(post=post)


def execute(root, n, code, script, name, cases):
    require(
        not root.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16, "external"
    )
    out = root / name
    out.mkdir(exist_ok=True)
    js = root / (name + ".mjs")
    if not js.exists():
        js.write_text(script)
    require(js.read_text() == script, "stale driver")
    jobs = []
    for q in cases:
        key = digest(q)
        dest = out / (key + ".json")
        if dest.exists():
            t = json.loads(dest.read_bytes())
            require(
                t["q"] == q
                and t["code"] == code.name
                and t["driver"] == digest(script),
                "old",
            )
        else:
            jobs.append(
                Job(
                    key,
                    ["node", "--v8-pool-size=1", str(js), str(code), json.dumps([q])],
                    timeout=180,
                )
            )
    print(name, "pending", len(jobs), flush=True)
    for i in range(0, len(jobs), n * 2):
        failures = []
        for v in run_jobs(jobs[i : i + 2 * n], n):
            if v.error or v.exitcode or v.timed_out or v.stdout_truncated:
                failures.append(
                    [v.key, v.error, v.stderr.decode(errors="replace")[:650]]
                )
                continue
            rec = json.loads(v.stdout)
            require(
                digest(rec["q"]) == v.key and rec["rankEligible"] is False,
                "wrong episode",
            )
            with (out / (v.key + ".json")).open("xb") as f:
                f.write(encode(rec | dict(driver=digest(script), code=code.name)))
        print(i, len(failures), failures[:1], flush=True)
        require(not failures, "bad row")


if __name__ == "__main__":
    root = Path(sys.argv[1])
    execute(root, int(sys.argv[2]), build(root), driver(), "door", plans())
