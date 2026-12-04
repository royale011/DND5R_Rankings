"""Transfer immutable fixed-menu and level receipts between the two new vector workers."""
from __future__ import annotations
import argparse
import base64
import gzip
import hashlib
import json
import os
import sqlite3
import zlib
from contextlib import closing
from math import fsum
from pathlib import Path
from .assignment import policy,registered_slot
from .store import connection,create,digest,identity_id,packed,unpack

COLUMNS=("n","own","n_raw","own_raw","n_unit","own_unit","central","unit","scarce","rich")
def atomic(path,data):
    path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_name(path.name+".writing-"+str(os.getpid()))
    tmp.write_bytes(data)
    if os.name=="nt":
        import sys
        from .store import HERE
        if str(HERE) not in sys.path:sys.path.insert(0,str(HERE))
        from official_damage_atomic import replace
        replace(tmp,path)
    else:os.replace(tmp,path)

def export(work,who,shelf,lv,edition,lanes=None,*,frozen_pc=False):
    work=Path(work);out=work/"exports";out.mkdir(parents=True,exist_ok=True)
    with closing(connection(work/"damage.sqlite3")) as db:
        db.execute("BEGIN")
        p=identity_id(db,who,shelf);cls=db.execute("SELECT base FROM identity WHERE id=?",(p,)).fetchone()[0]
        from .allocations import grant,host as local_host
        machine=local_host()
        if frozen_pc:
            from .pause_takeover import actual_frozen_ledger
            if not actual_frozen_ledger(work):raise ValueError('only the transferred immutable Windows ledger can reproduce its saved packet')
            machine='NERO-PC'
        transfer=grant(who,shelf,lv)
        if transfer:
            if transfer['receiver']!=machine:raise ValueError(('the actual numerical receiver must export its own case',who,lv))
        elif registered_slot(who,cls,lv,shelf) is None:raise ValueError(("PC does not own this case",who,lv))
        physical=list(db.execute("""SELECT v.*,c.lane FROM current_cell v JOIN cell c ON c.id=v.cell
                                 WHERE v.edition=? AND c.who=? AND c.level=? ORDER BY c.lane""",(edition,p,lv)))
        stamp=db.execute("SELECT 1 FROM sqlite_master WHERE name='active_source_lane'").fetchone()
        rules={r[0]:r[1] for r in db.execute("""SELECT a.cell,a.rule FROM active_source_lane a JOIN cell c ON a.cell=c.id
                          JOIN current_cell v ON v.cell=a.cell AND v.edition=a.edition AND v.proof=a.proof
                          WHERE a.edition=? AND c.who=? AND c.level=?""",(edition,p,lv))} if stamp else {}
        if not physical:return None
        have_bundles=db.execute("SELECT 1 FROM sqlite_master WHERE name='producing_bundle'").fetchone()
        bundles={r[0]:r[1] for r in db.execute("""SELECT b.cell,b.source_snapshot FROM producing_bundle b JOIN cell c ON b.cell=c.id
                         JOIN current_cell v ON b.cell=v.cell AND b.edition=v.edition AND b.proof=v.proof WHERE b.edition=? AND c.who=? AND c.level=?""",
                        (edition,p,lv))} if have_bundles else {}
        signature=digest((edition,who,shelf,lv,sorted(lanes or ()),[(r["lane"],r["proof"],rules.get(r["cell"]),bundles.get(r["cell"])) for r in physical],
                          [tuple(r) for r in db.execute("SELECT id,receipt FROM task WHERE edition=? AND who=? AND level=? AND status='done' ORDER BY id",(edition,p,lv))]))
        if transfer:signature=digest((signature,transfer['proof']))
        cache=out/"index.sqlite3"
        with closing(sqlite3.connect(cache,timeout=60)) as fingerprints:
            fingerprints.execute("CREATE TABLE IF NOT EXISTS packet(input TEXT PRIMARY KEY,name TEXT NOT NULL,size INTEGER NOT NULL,mtime INTEGER NOT NULL) WITHOUT ROWID")
            old=fingerprints.execute("SELECT name,size,mtime FROM packet WHERE input=?",(signature,)).fetchone()
            if old:
                path=out/old[0]
                if path.is_file() and (path.stat().st_size,path.stat().st_mtime_ns)==tuple(old[1:]):return path
        rows=[];values={}
        for row in physical:
            lane=row["lane"]
            if lanes and lane not in lanes:continue
            tickets=db.execute("SELECT id FROM task WHERE edition=? AND who=? AND level=? AND lane=? AND status='done'",
                               (edition,p,lv,lane)).fetchall()
            if not tickets:continue
            terms=[]
            for x in db.execute("""SELECT f.*,v.body,v.sha256 FROM current_fixed f JOIN current_value v ON f.measurement=v.measurement
                                  WHERE f.edition=? AND f.who=? AND f.level=? AND f.lane=? ORDER BY f.profile""",(edition,p,lv,lane)):
                if digest(x["body"])!=x["sha256"]:raise ValueError(("changed fixed receipt",who,lv,lane))
                values[x["measurement"]]=(x["sha256"],base64.b64encode(x["body"]).decode())
                terms.append([x["profile"],x["weight"],x["measurement"],x["receipt"],unpack(x["provenance"])])
            if len(terms)!=row["profile_count"] or digest([t[:4] for t in terms])!=row["proof"]:
                raise ValueError(("incomplete fixed input",who,lv,lane))
            part={"lane":lane,"requests":[x[0] for x in tickets],"terms":terms,"proof":row["proof"],"values":{k:row[k] for k in COLUMNS}}
            if row["cell"] in rules:part["printed_rule"]=rules[row["cell"]]
            if row["cell"] in bundles:part["produced_from"]=bundles[row["cell"]]
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='geometry_evidence'").fetchone():
                corrected=db.execute("""SELECT t.evidence,h.details FROM corrected_geometry t JOIN geometry_evidence h ON t.evidence=h.id
                    WHERE t.edition=? AND t.cell=? AND t.current_proof=?""",(edition,row["cell"],row["proof"])).fetchall()
                if corrected:part["geometry_supersessions"]={r[0]:unpack(r[1]) for r in corrected}
            rows.append(part)
    if not rows:return None
    doc={"schema":"strength-damage-handoff/1","assignment":policy()["sha256"],"host":transfer['receiver'] if transfer else "NERO-PC","edition":edition,
         "identity":who,"class":cls,"shelf":shelf,"level":lv,"cells":rows,"values":values}
    if transfer:doc['supplemental_assignment']=transfer['proof']
    raw=json.dumps(doc,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()
    packet=out/(hashlib.sha256(raw).hexdigest()+".json.gz")
    if not packet.is_file():atomic(packet,gzip.compress(raw,compresslevel=3,mtime=0))
    with closing(sqlite3.connect(cache,timeout=60)) as fingerprints, fingerprints:
        fingerprints.execute("INSERT OR REPLACE INTO packet VALUES(?,?,?,?)",(signature,packet.name,packet.stat().st_size,packet.stat().st_mtime_ns))
    return packet

def accept(directory,packet):
    from .replay import result_tables,now
    from .store import get_meta
    from .scope import included
    folder=Path(directory);p=Path(packet);raw=gzip.decompress(p.read_bytes());sha=hashlib.sha256(raw).hexdigest()
    if p.name!=sha+".json.gz":raise ValueError("content address mismatch")
    x=json.loads(raw);edition=x["edition"];who=x["identity"];shelf=x["shelf"];lv=x["level"];cls=x["class"]
    from .allocations import grant
    from .variant import source_of
    extra=grant(who,shelf,lv,fresh=True)
    if x.get('supplemental_assignment')!=(extra['proof'] if extra else None):raise ValueError(('unconfirmed supplemental assignment',who,shelf,lv))
    computing=extra['receiver'] if extra else 'NERO-PC'
    if not included(source_of(folder),who) or x["schema"]!="strength-damage-handoff/1" or x["assignment"]!=policy()["sha256"] or x["host"]!=computing or (registered_slot(who,cls,lv,shelf) is None)!=(computing=='NERO-FLOW'):
        raise ValueError(("unallocated input",who,lv))
    if edition!=policy()["edition"]:raise ValueError(("different physics edition",edition))
    keys={};pack={}
    for k,(content,encoded) in x["values"].items():
        blob=base64.b64decode(encoded,validate=True)
        if digest(blob)!=content:raise ValueError(("corrupt physical record",k))
        pack[k]=(content,blob);keys[k]=unpack(blob)
    db=create(folder);result_tables(db);new=0;unchanged=0;historical=0
    try:
        db.execute("""CREATE TABLE IF NOT EXISTS imported_pc_receipt(sha TEXT PRIMARY KEY,identity TEXT NOT NULL,
                  level INTEGER NOT NULL,cells INTEGER NOT NULL,received TEXT NOT NULL) WITHOUT ROWID""")
        person=identity_id(db,who,shelf);actual=db.execute("SELECT base FROM identity WHERE id=?",(person,)).fetchone()[0]
        if actual!=cls:raise ValueError(("class key differs",who,actual,cls))
        duplicate=db.execute("SELECT 1 FROM imported_pc_receipt WHERE sha=?",(sha,)).fetchone()
        with db:
            for r in x["cells"]:
                lane=r["lane"];terms=sorted(r["terms"],key=lambda t:t[0])
                if digest([t[:4] for t in terms])!=r["proof"] or abs(fsum(float(t[1]) for t in terms)-1)>1e-11:
                    raise ValueError(("fixed configuration proof",who,lv,lane))
                sample=[(float(t[1]),keys[t[2]]) for t in terms]
                def mean(f):return fsum(w*f(v) for w,v in sample)
                figures=[mean(lambda v,s=s,a=a:v[s][a]) for a in ("attributed","pct","unitAttributed") for s in ("N","own")]
                figures.extend(mean(lambda v,a=a:v[a]) for a in ("base","unit","scarce","rich"))
                if any(value!=r["values"][k] for k,value in zip(COLUMNS,figures,strict=True)):
                    raise ValueError(("unrounded confirmation conflict",who,lv,lane,figures,r["values"]))
                cell=db.execute("SELECT id FROM cell WHERE who=? AND level=? AND lane=?",(person,lv,lane)).fetchone()
                if cell is None:raise KeyError((who,lv,lane))
                cell=cell[0]
                from .source_revision import needed,prepare,certify,proven
                required=needed(who,lv);sent=r.get("printed_rule")
                if sent and required!=sent:
                    # A worker may finish the preceding printed rule across a
                    # source deployment. Preserve the authenticated packet as
                    # historical only; keep this edition's public cell unsigned
                    # until a receipt with the current rule is submitted.
                    db.execute("""CREATE TABLE IF NOT EXISTS previous_pc_source(sha TEXT,cell INTEGER,source_rule TEXT,proof TEXT,
                             expected_rule TEXT,PRIMARY KEY(sha,cell)) WITHOUT ROWID""")
                    prior=db.execute("SELECT 1 FROM previous_pc_source WHERE sha=? AND cell=?",(sha,cell)).fetchone()
                    for profile,weight,k,receipt,provenance in terms:
                        if digest(provenance)!=receipt:raise ValueError(("previous printed-source provenance",cell,k))
                        old=db.execute("SELECT body,sha256 FROM current_value WHERE measurement=?",(k,)).fetchone()
                        if old and (digest(old["body"])!=old["sha256"] or zlib.decompress(old["body"])!=zlib.decompress(pack[k][1])):
                            raise ValueError(("prior source physical data conflict",cell,k))
                        if not prior:
                            db.execute("INSERT OR IGNORE INTO current_value VALUES(?,?,?)",(k,pack[k][1],pack[k][0]))
                            db.execute("INSERT INTO archived_source_fixed VALUES(?,?,?,?,?,?,?,?,?,?)",
                                       (edition,person,lv,lane,profile,weight,k,receipt,packed(provenance),"replaced printed rule "+sent))
                    if not prior:
                        db.execute("INSERT INTO archived_source_cell VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                                   (edition,cell,r["proof"],*figures,len(terms),"replaced printed rule "+sent))
                    db.execute("INSERT OR IGNORE INTO previous_pc_source VALUES(?,?,?,?,?)",(sha,cell,sent,r["proof"],required))
                    historical+=1
                    continue
                if sent:
                    prepare(db,edition,cell,sent,commit=False)
                elif required and proven(db,edition,cell,required):
                    archived=db.execute("SELECT * FROM archived_source_cell WHERE edition=? AND cell=? AND proof=?",(edition,cell,r["proof"])).fetchone()
                    if archived and any(archived[k]!=r["values"][k] for k in COLUMNS):
                        raise ValueError(("older host result cannot replace a corrected printed scope",who,lv,lane))
                    if not archived:
                        db.execute("INSERT INTO archived_source_cell VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                                   (edition,cell,r["proof"],*figures,len(terms),required))
                        for profile,weight,k,receipt,provenance in terms:
                            if digest(provenance)!=receipt:raise ValueError(("historical source proof differs",profile))
                            db.execute("INSERT OR IGNORE INTO current_value VALUES(?,?,?)",(k,pack[k][1],pack[k][0]))
                            db.execute("INSERT INTO archived_source_fixed VALUES(?,?,?,?,?,?,?,?,?,?)",
                                       (edition,person,lv,lane,profile,weight,k,receipt,packed(provenance),required))
                    unchanged+=1
                    continue
                existing=db.execute("SELECT * FROM current_cell WHERE edition=? AND cell=?",(edition,cell)).fetchone()
                if existing is not None:
                    if r["proof"]==existing["proof"] and all(existing[k]==r["values"][k] for k in COLUMNS):
                        unchanged+=1
                    else:
                        from .geometry_audit import accept_revision
                        disposition=accept_revision(db,existing,r,edition,cell,person,lv,lane)
                        if disposition=="prior":historical+=1;continue
                        if disposition!="corrected":raise ValueError(("two hosts signed different complete outcomes",who,lv,lane))
                        existing=None
                for profile,weight,k,receipt,provenance in terms:
                    if digest(provenance)!=receipt:raise ValueError(("provenance mismatch",k))
                    q=db.execute("SELECT sha256 FROM current_value WHERE measurement=?",(k,)).fetchone()
                    if q and q[0]!=pack[k][0]:
                        prior=db.execute("SELECT body FROM current_value WHERE measurement=?",(k,)).fetchone()[0]
                        if digest(prior)!=q[0] or zlib.decompress(prior)!=zlib.decompress(pack[k][1]):
                            raise ValueError(("physical job conflict",k))
                    db.execute("INSERT OR IGNORE INTO current_value VALUES(?,?,?)",(k,pack[k][1],pack[k][0]))
                    previous=db.execute("SELECT measurement,receipt,weight FROM current_fixed WHERE edition=? AND who=? AND level=? AND lane=? AND profile=?",
                                         (edition,person,lv,lane,profile)).fetchone()
                    if previous and tuple(previous)!=(k,receipt,weight):raise ValueError(("fixed choice conflict",who,profile,lane))
                    db.execute("INSERT OR IGNORE INTO current_fixed VALUES(?,?,?,?,?,?,?,?,?)",
                               (edition,person,lv,lane,profile,weight,k,receipt,packed(provenance)))
                if existing is None:
                    db.execute("INSERT INTO current_cell VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",(edition,cell,r["proof"],*figures,len(terms)));new+=1
                if r.get("geometry_supersessions"):
                    from .geometry_audit import register_lineage
                    register_lineage(db,r,edition,cell)
                certify(db,edition,cell,sent,r["proof"])
                if r.get("produced_from"):
                    bundle=r["produced_from"]
                    if len(bundle)!=64 or any(c not in "0123456789abcdef" for c in bundle):raise ValueError(("invalid worker source bundle",bundle))
                    db.execute("INSERT OR IGNORE INTO producing_bundle VALUES(?,?,?,?,?)",(edition,cell,r["proof"],bundle,computing))
                # Older pending manifests may describe an identical case as an
                # audit instead of a solve. The complete display key is unchanged.
                db.execute("UPDATE task SET status='done',receipt=?,lease=NULL,updated_at=? WHERE edition=? AND who=? AND level=? AND lane=?",
                           (r["proof"],now(),edition,person,lv,lane))
            db.execute("INSERT OR IGNORE INTO imported_pc_receipt VALUES(?,?,?,?,?)",(sha,who,lv,len(x["cells"]),now()))
        from .base_ready import emit
        emit(folder,who)
        if extra and os.name=='posix':
            from .cross_host import received
            received(folder,extra)
        return {"sha256":sha,"identity":who,"shelf":shelf,"level":lv,"cells":len(x["cells"]),"new":new,"identical":unchanged,"previous_printed_rules":historical,
                "previously_received":bool(duplicate),"first":{k:x["cells"][0][k] for k in ("lane","proof","values")}}
    finally:db.close()

def drain(directory,max_packets=20,*,only_name=None):
    base=Path(directory);inbox=base/"damage-work/pc-incoming";result=[]
    if not inbox.is_dir():return []
    if only_name is not None and (Path(only_name).name!=only_name or not only_name.endswith(".json.gz")):raise ValueError("invalid packet name")
    targets=[inbox/only_name] if only_name else sorted(inbox.glob("*.json.gz"))[:max_packets]
    for path in targets:
        claimed=path.with_suffix(".claimed-"+str(os.getpid()))
        try:os.rename(path,claimed)
        except FileNotFoundError:continue
        try:
            # Keep the content-addressed filename at the verification interface.
            lease=inbox/"read"/str(os.getpid())/path.name;lease.parent.mkdir(parents=True,exist_ok=True);os.replace(claimed,lease)
            answer=accept(base,lease);result.append(answer)
            done=inbox/"accepted"/(answer["sha256"]+".json");atomic(done,json.dumps(answer,ensure_ascii=False,separators=(",",":")).encode())
            archive=inbox/"archive"/path.name;archive.parent.mkdir(exist_ok=True);os.replace(lease,archive)
        except Exception as exc:
            failed=inbox/"failed"/(path.name+".json");atomic(failed,json.dumps({"error":repr(exc)},ensure_ascii=False).encode())
            result.append({"quarantined":path.name,"error":repr(exc)})
    return result
if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("folder",type=Path);parser.add_argument("packet",type=Path)
    a=parser.parse_args();print(json.dumps(accept(a.folder,a.packet),ensure_ascii=False))
