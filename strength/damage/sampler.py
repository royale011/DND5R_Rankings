"""Read-only predecessor dice and a new, resumable sampling cache. Physical keys include the full joint event."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import ExitStack
from pathlib import Path
from .store import ROOT,STAGE,digest,legacy_imports

class Sampler:
    def __init__(self,output,kind,cls,lv,*,local_only=False):
        import os
        if os.name=='nt':
            policy=ROOT/'tmp/strength-vectors/execution-policy.json'
            if policy.is_file() and not json.loads(policy.read_bytes()).get('new_local_cpu_workers'):
                raise RuntimeError('NERO-PC numerical computation and local fallback were paused by the user')
        legacy_imports()
        from official_damage_barbs_kernel import Stream,program
        from official_damage_barbs_extension import combined
        from official_damage_barbs_kernel_fast import numeric_stream,selected
        from official_damage_barbs_inputs import SCRATCH
        from dpr.resource_matrix.subclasses.measure import JobCache
        from .portable import program as portable_program
        script,self.physics,native_physics=portable_program(kind)
        self.owned=ExitStack()
        if os.name=="nt":chosen=selected(script,self.physics)
        else:
            from .portable import selected_flow
            chosen=selected_flow(kind)
        endpoint=os.environ.get("DND5R_STRENGTH_REMOTE_DICE")
        if local_only or os.name!="nt":
            # On FLOW, both the character preparation and its numeric child run on
            # the same leased CPU cores; the Windows service cannot be a fallback.
            self.stream=Stream(chosen)
        else:
            from local_dice import wrap
            if endpoint is not None:
                from remote_dice import RemoteStream
                self.stream=wrap(RemoteStream(chosen,local_factory=Stream,endpoint=Path(endpoint)),self.physics)
            else:self.stream=wrap(Stream(chosen),self.physics)
        self.script=script
        self.export=os.environ.get("DND5R_STRENGTH_DICE_FIXTURES")
        self.owned.callback(self.stream.close)
        dbdir=Path(output)/"damage-work";dbdir.mkdir(parents=True,exist_ok=True)
        self.folder=Path(output);self.cls=cls;self.lv=lv;self.context_label=None
        self.db=sqlite3.connect(dbdir/(self.physics[:18]+"-"+digest((cls,lv))[:12]+".sqlite3"),timeout=90)
        self.owned.callback(self.db.close)
        self.db.executescript("""CREATE TABLE IF NOT EXISTS dice(h BLOB PRIMARY KEY,v BLOB NOT NULL) WITHOUT ROWID;""")
        self.priors=[self.db];self.values={};self.issued=0;self.reused=0;self.kind=kind
        from .variant import source_of
        base=source_of(output)
        if base!=Path(output).resolve():
            inherited=base/"damage-work"/(self.physics[:18]+"-"+digest((cls,lv))[:12]+".sqlite3")
            if inherited.is_file():
                shared=sqlite3.connect(inherited.resolve().as_uri()+"?mode=ro",uri=True,timeout=90)
                self.owned.callback(shared.close);self.priors.append(shared)
        # The old stores are consulted strictly at an identical physics revision and
        # full (target, common roll, action history, ownership, trial count, seed) key.
        old=SCRATCH/("dice-"+self.physics[:16])/(cls+"-"+str(lv)+".sqlite3")
        if old.exists():
            d=sqlite3.connect(old.resolve().as_uri()+"?mode=ro",uri=True,timeout=90)
            self.owned.callback(d.close);self.priors.append(d)
        from official_damage_barbs_cache_audit import reader
        cross=reader(self.physics,lv)
        if cross is not None:self.owned.callback(cross.close);self.priors.append(cross)
        self.raw_misses=0;self.normalized_issued=0;self.state_program=None
        self.alias_stream=None
        from . import alias_checks
        ready=getattr(alias_checks,"approved_current",None)
        if ready is not None and ready(self.physics):
            from official_damage_barbs_alias import SameDice
            def checked_stream(work,n,seed):
                result=self.stream(work,n,seed)
                self.normalized_issued+=len(result)
                return result
            self.alias_stream=SameDice(self,checked_stream)
            self.owned.callback(self.alias_stream.close)

    def __enter__(self):return self
    def __exit__(self,*args):self.owned.close()

    def __call__(self,jobs,samples,seed):
        if any("replicaFace" in e for job in jobs for t in job["turns"] for e in t):
            from dpr.resource_matrix.subclasses.artificer_elements import sample_jobs
            return sample_jobs(jobs,samples,seed,self.numeric)
        return self.numeric(jobs,samples,seed)

    def numeric(self,jobs,samples,seed):
        from dpr.resource_matrix.subclasses.measure import dice_event
        from . import state_kernel
        prefix=f"{samples}/{seed}/".encode();ids=[];todo={}
        for job in jobs:
            physical={**job,"turns":[[dice_event(e) for e in t] for t in job["turns"]]}
            if state_kernel.has(physical["turns"]):
                if self.state_program is None:
                    from official_damage_barbs_kernel import Stream
                    executable,unique=state_kernel.verified(self.kind)
                    stream=Stream(executable);self.owned.callback(stream.close)
                    self.state_program=(stream,unique)
                physical["sourceStateSha256"]=self.state_program[1]
            h=hashlib.blake2b(prefix+json.dumps(physical,sort_keys=True,separators=(",",":")).encode(),digest_size=16).digest()
            ids.append(h)
            if h not in self.values:todo[h]=physical
        for database in self.priors:
            keys=list(todo)
            for start in range(0,len(keys),500):
                part=keys[start:start+500]
                for key,v in database.execute("SELECT h,v FROM dice WHERE h IN ("+",".join("?" for _ in part)+")",part):
                    self.values[key]=json.loads(v);todo.pop(key,None);self.reused+=1
        from .peer_dice import apply as peer_hits,finish as verify_peers
        probe=peer_hits(self,todo,samples,seed)
        if self.export and jobs:
            folder=Path(self.export);folder.mkdir(exist_ok=True,parents=True)
            dest=folder/f"new-card-{self.kind}-{samples}.json"
            if not dest.is_file():
                fixture=[{**j,"turns":[[dice_event(e) for e in tr] for tr in j["turns"]]} for j in jobs[:48]]
                content={"kernel":str(self.script),"physics":self.physics,"trials":samples,"seed":seed,"jobs":fixture}
                dest.write_text(json.dumps(content,ensure_ascii=False,separators=(",",":")),"utf8")
        work=list(todo.items())
        from .alias_checks import capture,possible
        if work and possible(self.cls,self.lv):capture(self.folder,[row for row in work if "sourceStateSha256" not in row[1]],self.physics,samples,seed,self.context_label)
        for start in range(0,len(work),800):
            chunk=work[start:start+800];sent=self.normalized_issued
            special=[(i,v) for i,(_k,v) in enumerate(chunk) if "sourceStateSha256" in v]
            if special:
                ordinary=[(i,v) for i,(_k,v) in enumerate(chunk) if "sourceStateSha256" not in v]
                raw=[None]*len(chunk)
                for events,worker in ((ordinary,self.alias_stream or self.stream),(special,self.state_program[0])):
                    if not events:continue
                    answers=worker([v for i,v in events],samples,seed)
                    for (i,v),response in zip(events,answers,strict=True):raw[i]=response
            else:raw=(self.alias_stream or self.stream)([v for k,v in chunk],samples,seed)
            if len(raw)!=len(chunk):raise ValueError("incomplete physical stream")
            with self.db:
                for (key,_),v in zip(chunk,raw,strict=True):
                    self.values[key]=v
                    self.db.execute("INSERT OR IGNORE INTO dice VALUES(?,?)",(key,json.dumps(v,separators=(",",":"))))
            new=self.normalized_issued-sent+len(special) if self.alias_stream else len(raw)
            self.issued+=new;self.raw_misses+=len(raw);self.reused+=len(raw)-new
        verify_peers(probe,self.values)
        result=[self.values[key] for key in ids]
        if len(self.values)>125000:self.values.clear()
        return result
