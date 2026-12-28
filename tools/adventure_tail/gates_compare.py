"""A second, differently priced Dispel Magic on the same black gate."""

import json
import time
from itertools import batched
from pathlib import Path

import branch
import ledger
import library
import play
import review

from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.validation import digest, encode, verify_bundle
from strength.physical_workers import Job, run_jobs
from strength.storage import checksum

HERE = Path(__file__).resolve().parent
edit = branch.edit


def native(old, root):
    files = opened(old)
    name = "adventure/native_payments.mjs"
    s = files[name].decode()
    s = edit(
        s,
        "return {state,inventoryRevision,version:digest([nonce,epoch,accessRevision,inventoryRevision,state])};",
        """const key=[nonce,epoch,accessRevision,inventoryRevision];
    const version=digest([...key,state]);
    if(id==='cleric')snapshots.set(version,key);
    return {state,inventoryRevision,version};""",
    )
    s += """
const snapshots=new Map();
export function clearTrail(){snapshots.clear();}
export function revalue(previous,state){
 const key=snapshots.get(previous.version);
 check(key&&digest([...key,previous.state])===previous.version,'unknown snapshot');
 return digest([...key,state]);
}
"""
    files[name] = s.encode()
    return seal(root, files)


def program(cache, home):
    ledger.check_space(home, 1 << 29)
    home.mkdir()
    root = home / "programs"
    root.mkdir()
    catalog, _ = library.validate(cache, "doors", branch.CACHE)
    sources = {r["unit"] for r in catalog if r["day"] == "doors"}
    require(len(sources) == 1, "unexpected input")
    raw = cache / sources.pop()
    base = opened(raw)
    key = json.loads(base["doomvault.json"])["native"]
    prepared = native(raw.parent / key, root)
    allfiles = {k: v.replace(key.encode(), prepared.name.encode()) for k, v in base.items()}
    allfiles["twin.mjs"] = (
        (HERE / "twin.mjs").read_bytes()
        + f"\nexport {{revalue,clearTrail}} from '../{prepared.name}/adventure/native_payments.mjs';\n".encode()
    )
    unit = seal(root, allfiles)
    s = (cache / "observers/doors.mjs").read_text()
    driver = edit(
        s,
        "if(rescue!=='higher'){phase.support=!!select(p,C,'cast-dispel-magic',{target:name,route:'slot',rank:3});}",
        """if(rescue!=='higher'){phase.support=!!dispel(p,name);}""",
    )
    driver = edit(
        driver,
        "function trial(q){",
        """let grade,watch,proof,following;
function dispel(p,name){
 const has=g=>d=>d.adapterId==='cast-dispel-magic'&&d.target===name&&d.route==='slot'&&d.rank===g;
 if(name!=='g31')return select(p,C,'cast-dispel-magic',{target:name,route:'slot',rank:3});
 let chosen=null;
 p.turn(C,v=>{
   if(chosen)return null;
   const a=v.attempts.find(has(3)),b=v.attempts.find(has(4));
   if(a&&b){
     assert.deepEqual({...a,rank:4},b);
     assert(v.own.state.slots[2]>0&&v.own.state.slots[3]>0);
     proof.offered++;
     proof.fork=performance.now();
     chosen=grade===3?a:b;
   }else chosen=a??null;
   return chosen;
 });
 return chosen;
}
function trial(q){
 proof={offered:0,reason:null,reads:0,render:0}; following=null;""",
    )
    (home / "independent.mjs").write_text(
        driver.split("const delta=await load('choice');")[0] + independent_tail()
    )
    s = driver
    s = edit(s, "}),p=day.player;", """}),p=observer(day.player);""")
    s = edit(
        s,
        " const r=day.result(),audit=day.session.audit();",
        """ const r=day.result(),all=day.session.audit();
 function render(audit,actors){""",
    )
    s = edit(
        s,
        "stamp:hash(audit),rankEligible:false};",
        """stamp:hash(audit),rankEligible:false};
 }
 const actual=render(all,actors);
 if(watch&&proof.offered===1&&!proof.reason){
    const rendering=performance.now();
    const paid=all.filter(e=>e.adapterId==='cast-dispel-magic'&&e.actorId===C&&e.declaration.target==='g31'&&e.type==='payment'&&e.accepted);
    if(paid.length!==1||paid[0].declaration.rank!==grade)proof.reason='unconfirmed';
    else{
       const first=all.findIndex(e=>e.actionId===paid[0].actionId);
       try{
         const log=rewrite(all,{...paid[0],first},grade,7-grade,revalue);
         const otherActors=()=>actors().map(([id,hp,v])=>[id,hp,id===C?project(v,grade,7-grade):v]);
         following=render(log,otherActors);
       }catch(err){proof.reason='incomplete';if(process.env.DEBUG_REUSE)console.error(err);}
    }
    proof.render=performance.now()-rendering;
 }
 return actual;""",
    )
    s = s.split("const delta=await load('choice');")[0] + (HERE / "handoff.inc").read_text()
    (home / "joint.mjs").write_text(s)
    meta = {
        "raw": raw.name,
        "unit": unit.name,
        "original": checksum(cache / "observers/doors.mjs"),
        "code": [checksum(home / k) for k in ("independent.mjs", "joint.mjs")],
        "rankEligible": False,
    }
    (home / "setup.json").write_bytes(encode(meta))
    print(unit.name)


def independent_tail():
    return """
const delta=await load('choice');
function observer(p){return p;}
""" + (HERE / "handoff.inc").read_text().split("// common entry")[1]


def run(cache, home, dest, ids, mode, workers=16, width=4, debug=False):
    ledger.check_space(dest, 1 << 29)
    dest.mkdir()
    meta = play.read(home / "setup.json")
    live = mode != "direct"
    require(
        len(set(ids)) == len(ids)
        and set(ids) <= set(range(244, 500))
        and mode in ("direct", "forward", "reverse"),
        "unsupported roster",
    )
    rows, prior = review.index(review.load(review.DEST))
    require(
        meta["raw"] == Path(rows[244]["unit"]).name
        and checksum(cache / "observers/doors.mjs") == meta["original"],
        "source changed",
    )
    script = home / ("joint.mjs" if live else "independent.mjs")
    require(checksum(script) == meta["code"][int(live)], "changed script")
    unit = home / "programs" / meta["unit"] if live else cache / rows[244]["unit"]
    verify_bundle(unit, unit.name)
    parent = play.read(unit / "doomvault.json")["native"]
    verify_bundle(unit.parent / parent, parent)
    groups = list(batched(ids, width))
    jobs = []
    for group in groups:
        req = []
        for i in group:
            out = dest / str(i)
            out.mkdir()
            req.append({"q": rows[i]["request"], "mode": mode, "folder": str(out)})
        jobs.append(
            Job(
                str(group[0]),
                ["node", "--v8-pool-size=1", str(script), str(unit), encode(req).decode()],
                env={
                    "DRAW_RULE": "separate",
                    "DRAW_CHECK": "clean",
                    "DEBUG_REUSE": "1" if debug else "",
                },
                timeout=300,
            )
        )
    t = time.perf_counter()
    work = run_jobs(jobs, workers)
    seconds = time.perf_counter() - t
    output = []
    wrong = []
    for group, r in zip(groups, work, strict=True):
        require(
            not (r.exitcode or r.timed_out or r.error or r.stdout_truncated),
            r.stderr.decode()[-1200:],
        )
        if debug and r.stderr:
            print(r.stderr.decode()[:650])
        for i, row in zip(group, r.stdout.splitlines(), strict=True):
            data = [play.data(dest / str(i) / (m + ".gz")) for m in ("3", "4")]
            expected = prior[i, "parent", 0]
            signatures = []
            for k, o in enumerate(data):
                verify = ledger.identify(o)
                signatures.append(
                    [
                        verify,
                        digest(o["journal"]),
                        o["record"]["actors"][1][-1],
                        o["record"]["passed"],
                        o["record"]["at"],
                    ]
                )
                if not k and (verify != expected[0] or o["journal"] != expected[1]):
                    wrong.append([i, "prior"])
                if live:
                    independent = play.data(home / "direct" / str(i) / (str(3 + k) + ".gz"))
                    if independent != o:
                        wrong.append(
                            [
                                i,
                                k + 3,
                                [
                                    name
                                    for name, value in independent["record"].items()
                                    if value != o["record"][name]
                                ],
                            ]
                        )
            output.append([i, json.loads(row), signatures])
    rec = {
        "meta": meta,
        "mode": mode,
        "items": output,
        "workers": workers,
        "width": width,
        "seconds": seconds,
        "bad": wrong,
        "rankEligible": False,
    }
    (dest / "index.json").write_bytes(encode(rec))
    from collections import Counter

    print(
        mode,
        len(ids),
        seconds,
        len(wrong),
        wrong[:3],
        Counter((e[1]["kind"], e[1]["reason"]) for e in output),
        flush=True,
    )
    require(not wrong, "different replay")
