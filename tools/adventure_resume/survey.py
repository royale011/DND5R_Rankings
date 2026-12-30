"""Observe, without coalescing, what survives the delayed movement."""

import shutil
import sys
from pathlib import Path

import branch
import path_probe
import play

from strength.adventure.continuity_edition import opened, seal
from strength.adventure.validation import encode


def create(delayed, out, wait=False):
    out.mkdir()
    prior = delayed / "programs" / play.read(delayed / "visit.json")["version"]
    native = play.read(prior / "doomvault.json")["native"]
    shutil.copytree(prior.parent / native, out / "programs" / native)
    pack = opened(prior)
    name = "route.mjs"
    code = pack[name].decode()
    code += """
export function observe(name) {
 const parts=roots();
 const session=parts.find(([k])=>k==='session')[1];
 const log=session[13];
 const frame=log.slice(-1)[0]?.at;
 session[13]=log.length;
 // Diagnostic only. The actual decision to reuse never uses these digests.
 const components=parts.map(([k,array])=>[k,array.map((v)=>stamp(identity()(v)))]);
 active.notes??=[];
 const entries=parts.find(([k])=>k==='information')[1][2];
 const memory=[...entries].map(([who,items])=>[who,items.map(v=>[v.subject,v.predicate,v.value,v.at,v.validUntil??null])]);
 const bare=memory.map(([who,facts])=>[who,facts.map(f=>f.slice(0,3))]);
 const dedup=bare.map(([who,list])=>[who,[...new Set(list.map(x=>JSON.stringify(x)))].sort()]);
 const timed=memory.map(([who,list])=>[who,[...new Set(list.map(x=>JSON.stringify(x)))].sort()]);
 const recent=memory.map(([who,list])=>[who,list.filter(q=>q[3]===36||q[3]===42).map(x=>[x[0],x[1],x[3]])]);
 const pending=session[10].map(e=>[e.at,e.adapterId,e.actorId]);
 active.notes.push({name,frame,count:log.length,components,
  dedup:stamp(JSON.stringify(dedup)),timed:stamp(JSON.stringify(timed)),recent,
  memory:stamp(JSON.stringify(memory)),bare:stamp(JSON.stringify(bare)),pending:stamp(JSON.stringify(pending)),
  observed:memory.map(([id,list])=>[id,list.length,list.slice(-3).map(r=>r[3])])});
}
"""
    pack[name] = code.encode()
    name = "doomvault_approach_policy.mjs"
    code = pack[name].decode()
    code = branch.edit(code, "import {passage}", "import {passage,observe}")
    code = branch.edit(code, "return 'shard cavern';", "return 'shard cavern';observe('barracks');")
    code = branch.edit(code, "return 'barracks';", "return 'barracks';observe('after fight');")
    code = branch.edit(
        code,
        "  const stopped=reachCourt(p,options);if(stopped)return stopped;",
        "  const stopped=reachCourt(p,options);observe('court');if(stopped)return stopped;",
    )
    if wait:
        code = branch.edit(
            code,
            "if(early && id==='wizard' && i===1 && tries===0)return null;",
            "if(early && id==='wizard' && i===1 && tries<=1)return null;",
        )
    pack[name] = code.encode()
    unit = seal(out / "programs", pack)
    text = (delayed / "visit.mjs").read_text()
    text = branch.edit(text, "const {startRoute,endRoute}", "const {startRoute,endRoute,observe}")
    text = branch.edit(text, " const info=endRoute();", " observe('end');const info=endRoute();")
    text = branch.edit(text, "other,proof:info.receipt", "other,proof:info.notes")
    text = branch.edit(text, "proof:one.proof});", "proof:{a:one.proof,b:twoNotes,same:false}});")
    text = branch.edit(
        text,
        "const two=one.shared??play(q,reverse?'plain':'early').main;",
        "const next=play(q,'early'),two=next.main,twoNotes=next.proof;",
    )
    (out / "visit.mjs").write_text(text)
    (out / "visit.json").write_bytes(encode({"version": unit.name}))


def differences(item):
    a, b = item
    changes = []
    for (k, left), (t, right) in zip(a["components"], b["components"], strict=True):
        assert k == t
        diff = [i for i, (x, y) in enumerate(zip(left, right, strict=True)) if x != y]
        if diff:
            changes.append((k, diff))
    return [
        a["name"],
        a["frame"],
        b["frame"],
        b["count"] - a["count"],
        changes,
        {k: a[k] == b[k] for k in ("memory", "bare", "pending", "observed", "dedup", "timed")},
    ]


if __name__ == "__main__":
    work = Path(sys.argv[1])
    out = work / "observe"
    create(work / "delay", out)
    cohort = [
        level + lane + batch + n
        for level in (244, 372)
        for lane in (0, 64)
        for batch in (0, 32)
        for n in (0, 1, 11, 23)
    ]
    path_probe.run(out, out / "raw", cohort, "direct", workers=16)
    for i, t, h, g, r in play.read(out / "raw/result.json")["items"]:
        print(i, [differences(z) for z in zip(r["a"], r["b"])])
