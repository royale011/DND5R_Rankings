"""Settle uncached, reconstructed physical jobs only into an independent scratch ledger."""
from collections import Counter
import hashlib
import json
import sqlite3
import time
from functools import cache

from native_jobs.encoding import JobJSON, verified_backend
from official_damage_barbs_kernel import Stream, program
from official_damage_barbs_kernel_fast import numeric_stream, selected


@cache
def encoder():
    native=verified_backend()
    return JobJSON(native) if native is not None else json


def encoded(job):
    return encoder().dumps(job,sort_keys=True,separators=(",",":")).encode()


def physical_key(job, n, seed):
    body = encoded(job)
    return hashlib.blake2b(f"{n}/{seed}/".encode()+body,digest_size=16).digest()


FLAGS=frozenset(("simulacrumActor","deployedActor","pet","npcId","scc","sccBurn","newOwnerTurn","offTurn",
                 "targetEnd","targetStart","link","pactWarpStart","dunamancy","tableFace","topple",
                 "searing","burnDC","teamAutoFailMask","teamAutoCritMask","teamSaveDisadvMask"))


def stratum(job,n,seed):
    kinds=set()
    features=set()
    for turn in job["turns"]:
        for event in turn:
            kinds.add(event.get("kind","other"))
            features.update(k for k in FLAGS.intersection(event) if event[k])
    return f"{n}/{seed}/{job['target'].get('count',1)}/"+",".join(sorted(kinds))+"/"+",".join(sorted(features))


class DrawBudget(Exception):
    """A later admission can continue from independent physical receipts."""


class ColdSampler:
    def __init__(self,path,limit=1000,check_stride=1):
        self.db = sqlite3.connect(path)
        self.db.execute("CREATE TABLE IF NOT EXISTS dice(h BLOB PRIMARY KEY,v TEXT NOT NULL) WITHOUT ROWID")
        self.db.execute("CREATE TABLE IF NOT EXISTS proofs(h BLOB PRIMARY KEY, n INTEGER, seed INTEGER, job BLOB, value_sha TEXT) WITHOUT ROWID")
        self.db.execute("CREATE TABLE IF NOT EXISTS independent(h BLOB PRIMARY KEY, value_sha TEXT) WITHOUT ROWID")
        self.db.execute("CREATE TABLE IF NOT EXISTS strata(label TEXT PRIMARY KEY,h BLOB NOT NULL) WITHOUT ROWID")
        self.stream = self.reference = None
        self.controls = Counter()
        self.tested = Counter()
        self.check_stride = check_stride
        self.covered={label for label, in self.db.execute("SELECT label FROM strata")}
        self.wall = self.control_wall = 0.
        self.limit = limit

    def put(self,h,v):
        raw = json.dumps(v,separators=(",",":"))
        old = self.db.execute("SELECT v FROM dice WHERE h=?",(h,)).fetchone()
        if old and json.loads(old[0]) != v:
            raise ValueError("physical result conflicts with independent scratch cache")
        self.db.execute("INSERT OR IGNORE INTO dice VALUES (?,?)",(h,raw))

    def resolve(self, rows, n, seed):
        import zlib
        if sum(self.controls.values()) + len(rows) > self.limit:
            raise DrawBudget(("per-admission physical ticket limit",n,len(rows),self.limit))
        if self.stream is None:
            path,physics = program()
            self.stream = numeric_stream(selected(path,physics),physics,Stream)
            # Independent unoptimized local implementation, same frozen JS and seeds.
            self.reference = Stream(path)
        keys = list(rows)
        out = {}
        for start in range(0,len(keys),800):
            chunk = keys[start:start+800]
            jobs = [rows[k] for k in chunk]
            bodies=[encoded(j) for j in jobs]
            prefix=f"{n}/{seed}/".encode()
            if any(hashlib.blake2b(prefix+body,digest_size=16).digest()!=h for h,body in zip(chunk,bodies,strict=True)):
                raise ValueError("invalid returned physical key")
            t = time.perf_counter()
            values = self.stream(jobs,n,seed)
            self.wall += time.perf_counter()-t
            t = time.perf_counter()
            labels=[stratum(j,n,seed) for j in jobs] if self.check_stride!=1 else []
            must={}
            for i,label in enumerate(labels):
                if label not in self.covered and (label not in must or chunk[i]<chunk[must[label]]):
                    must[label]=i
            indices=sorted(set(must.values())|{i for i,h in enumerate(chunk) if int.from_bytes(h[:4],"big")%self.check_stride==0
                          or i==0 and not self.tested[n]})
            other = self.reference([jobs[i] for i in indices],n,seed) if indices else []
            self.control_wall += time.perf_counter()-t
            if len(values)!=len(jobs):
                raise ValueError("certified and independent Node projections disagree")
            if [values[i] for i in indices]!=other:
                bad={labels[i] if labels else "all" for i,v in zip(indices,other,strict=True) if values[i]!=v}
                affected=[i for i in range(len(jobs)) if not labels or labels[i] in bad]
                verified=self.reference([jobs[i] for i in affected],n,seed)
                differences=[chunk[i].hex() for i,v in zip(affected,verified,strict=True) if values[i]!=v]
                raise ValueError(("mismatching strata fully rechecked in this batch; no publication",sorted(bad),differences))
            with self.db:
                for h,bytes_,v in zip(chunk,bodies,values,strict=True):
                    self.put(h,v)
                    body = zlib.compress(bytes_,3)
                    value_sha = hashlib.sha256(json.dumps(v,separators=(",",":")).encode()).hexdigest()
                    self.db.execute("INSERT OR IGNORE INTO proofs VALUES (?,?,?,?,?)",(h,n,seed,body,value_sha))
                    out[h] = v
                for i in indices:
                    code=hashlib.sha256(json.dumps(values[i],separators=(",",":")).encode()).hexdigest()
                    self.db.execute("INSERT OR IGNORE INTO independent VALUES (?,?)",(chunk[i],code))
                for label,i in must.items():
                    self.db.execute("INSERT OR IGNORE INTO strata VALUES (?,?)",(label,chunk[i]))
            self.covered.update(must)
            self.controls[n] += len(chunk)
            self.tested[n] += len(indices)
        return out

    def close(self):
        for stream in (self.stream,self.reference):
            if stream is not None:
                stream.close()
        self.db.close()
