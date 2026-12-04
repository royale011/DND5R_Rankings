"""A source-specific weapon advantage that depends on the current victim's actual remaining HP."""
from contextlib import closing
from functools import cache
from pathlib import Path
import hashlib
import json
import os
import tempfile
from .portable import program,CANONICAL_ORB
from .store import ROOT,digest

FIELD="sourceEdgeAtHalfHp"
def has(turns):
    return any(e.get(FIELD) for t in turns for e in t)

@cache
def module(kind):
    original,common,_=program(kind);source=original.read_text("utf8")
    old="Boolean(job.paralyzed||e.edge||granted||"
    new="Boolean(job.paralyzed||e.edge||(e.sourceEdgeAtHalfHp && dmg[victim]+prior[victim]>=hp/2 && dmg[victim]+prior[victim]<hp)||granted||"
    if source.count(old)!=1:raise ValueError("the certified per-attack advantage point has changed")
    extra=source.replace(old,new)
    orb=(ROOT/"dpr/resource_matrix/subclasses/orb.mjs").resolve().as_uri()
    if extra.count('from "'+orb+'"')!=1:raise ValueError("unknown imported orb")
    neutral=extra.replace('from "'+orb+'"','from "'+CANONICAL_ORB+'"')
    helpers=[(original.parent/f).read_text("utf8") for f in ("martial.mjs","dunamancy.mjs")]
    sha=hashlib.sha256("\0".join((neutral,*helpers)).encode()).hexdigest()
    out=original.with_name("simulate-source-half-hp-"+sha[:18]+".mjs")
    if not out.is_file():
        with tempfile.NamedTemporaryFile(dir=out.parent,mode="w",encoding="utf8",newline="\n",delete=False) as fp:
            fp.write(extra);tmp=Path(fp.name)
        os.replace(tmp,out)
    if out.read_text("utf8")!=extra:raise ValueError("source kernel has been modified")
    return out,sha,common

def controls(kind):
    from .store import legacy_imports
    legacy_imports()
    from official_damage_barbs_kernel import Stream
    from dpr.resource_matrix.model import attack,auto,dice,targets
    specialized,sha,common=module(kind);baseline=program(kind)[0];target=dict(targets()[5,"close_burst"],hp=20)
    normal=attack(dice(1,6),3,6);tagged=dict(normal,sourceEdgeAtHalfHp=True)
    checks=[]
    with closing(Stream(baseline)) as direct,closing(Stream(specialized)) as new:
        for hp_loss,expect in ((0,False),(9,False),(10,True),(12,True),(20,False)):
            prefix=[auto([],hp_loss)]
            def job(events):return {"target":target,"turns":[events],"salt":184,"report":True,"actorReport":True,"trajectory":True}
            refs=[job([*prefix,dict(normal,edge=expect)]),job([*prefix,normal])]
            for n,seed in ((256,7183241),(8192,7189384)):
                raw=direct(refs,n,seed)
                actual=new([job([*prefix,tagged]),refs[1]],n,seed)
                if actual!=raw:raise ValueError(("current bloodied advantage",kind,hp_loss,n,raw,actual))
                checks.append((hp_loss,n,digest(actual)))
        split=job([auto([],6),tagged,tagged]);many=job([auto([],6),dict(tagged,count=2)])
        if new([split],8192,7189384)!=new([many],8192,7189384):raise ValueError("the victim's HP was not reassessed between attacks")
    return {"source":common,"supplemental":sha,"cases":checks,"counted_attack_equals_two_individual_attacks":True}

@cache
def verified(kind):
    f=Path(__file__).with_name("bloodied-attack-controls.json")
    path,sha,common=module(kind)
    if not f.is_file():raise ValueError("new HP-dependent rules need their ordered joint-attack controls")
    proofs=json.loads(f.read_text("utf8"))
    if not any(d["source"]==common and d["supplemental"]==sha and len(d["cases"])==10 and d["counted_attack_equals_two_individual_attacks"]
               for d in proofs):raise ValueError(("unqualified HP-dependent source rule",kind))
    return path,sha
