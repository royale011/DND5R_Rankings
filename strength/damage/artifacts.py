"""Package the PC-only action graphs and source manuscripts without touching running writers."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import shlex
import sqlite3
import subprocess
from .store import connection,file_sha
from .handoff import atomic
from .assignment import SLOTS

SSH=("ssh","-o","BatchMode=yes","-o","StrictHostKeyChecking=yes","-o","ConnectTimeout=10",os.environ.get("DND5R_WORKER_HOST","dnd5r-worker"))
BASE=os.environ.get("DND5R_WORKER_ROOT",".cache/dnd5r-strength/workspace")
STAGE="tmp/strength-vectors/stage"

def snapshot(root,output,*,verified_source_grid=False,phase="complete",signature=None):
    """Create a consistent read-only SQL snapshot for each completed host source."""
    if phase not in ("classes","named","complete"):raise ValueError(phase)
    root=Path(root);out=Path(output);out.mkdir(parents=True,exist_ok=True);items=[]
    manifest=out/"damage-extra-sources.json"
    if signature and manifest.is_file():
        saved=json.loads(manifest.read_bytes())
        if saved.get("phase")==phase and saved.get("signature")==signature and all((out/r["file"]).is_file() and (out/r["file"]).stat().st_size==r["size"] for r in saved["files"]):
            return saved
    for slot,name in enumerate([x[0] for x in SLOTS]+["named"]):
        if phase=="classes" and name=="named" or phase=="named" and name!="named":continue
        src=root/name
        if name=="named":
            from .seal import check_named
            status=check_named(src)
            if not status["complete"]:raise ValueError(("named build physics still running",status))
            if list((src/"failed").glob("*.json")):raise ValueError("unresolved named source cases")
        else:
            status=json.loads((src/"dispatch.json").read_text("utf8"))
            if not verified_source_grid and (not status.get("finished") or status.get("failed")):raise ValueError(("PC source lane is still active or has errors",name))
        files=[(src/"damage-actions.sqlite3",f"damage-actions-pc-{name.lower()}.sqlite3")]
        files.extend((x,x.stem+"-pc-"+name.lower()+".sqlite3") for x in sorted(src.glob("damage-recipes-*.sqlite3")))
        if name=="named":
            files.append((src/"damage-build-results.sqlite3","damage-build-results.sqlite3"))
        if (src/"damage-current-witness.sqlite3").is_file():
            files.append((src/"damage-current-witness.sqlite3","damage-current-witness-pc-"+name.lower()+".sqlite3"))
        if (src/"damage-geometry.sqlite3").is_file():
            files.append((src/"damage-geometry.sqlite3","damage-geometry-pc-"+name.lower()+".sqlite3"))
        for f,basename in files:
            if not f.is_file():continue
            dest=out/basename;temp=out/(basename+".building")
            # A completed, fully closed DB can be safely copied once. Back up
            # live WALs with SQLite to avoid racing a partially checkpointed WAL.
            with closing(connection(f)) as source,closing(sqlite3.connect(temp)) as copy:
                source.backup(copy,pages=4096)
                if copy.execute("PRAGMA quick_check").fetchone()[0]!="ok":raise ValueError(("damaged payload",f))
                copy.execute("PRAGMA journal_mode=DELETE")
            os.replace(temp,dest)
            items.append({"file":basename,"size":dest.stat().st_size,"sha256":file_sha(dest),"origin":name})
    if phase!="named":
        from .peer_dice import archive
        evidence=out/"damage-peer-physics-pc.sqlite3";h=archive(evidence,[root/name/"damage-work/costs.sqlite3" for name,_ in SLOTS]);items.append({
               "file":evidence.name,"origin":"class cache controls","size":evidence.stat().st_size,"sha256":h})
    record={"schema":2,"host":"NERO-PC","phase":phase,"signature":signature,"files":items}
    atomic(out/"damage-extra-sources.json",json.dumps(record,ensure_ascii=False,indent=2).encode())
    return record

def publish_combined(stage,fallback):
    """Serialize only the source index; each phase has already verified its independent SQLite files."""
    from .menu_leases import try_lease
    from .resumed_evidence import merge_extra
    from .store import digest
    import time
    stage=Path(stage);folder=stage/'damage-work'/'source-phase-locks';key=digest('combined frozen, manuscript, and resumed graph index')
    while (lock:=try_lease(folder,key)) is None:time.sleep(.1)
    with closing(lock):
        parts={}
        for group in ('classes','named'):
            file=stage/('damage-pc-'+group+'-sources.json')
            if file.is_file():parts[group]=json.loads(file.read_bytes())
        if parts and not (fallback.get('phase')=='complete' and 'source_signatures' not in fallback):
            values=[r for part in parts.values() for r in part['files']]
            if len({r['file'] for r in values})!=len(values):raise ValueError('source phases use overlapping names')
            merged={'schema':2,'host':'NERO-PC','phase':'complete' if len(parts)==2 else next(iter(parts)),
                    'source_signatures':{name:r.get('signature') for name,r in parts.items()},'files':values}
        else:merged=fallback
        merged=merge_extra(stage,merged)
        recovered=stage/'damage-reconstructed-current-menus.json'
        if recovered.is_file():
            restored=json.loads(recovered.read_bytes());original=[r for r in merged['files'] if r['origin']!='reconstructed original payment']
            merged={**merged,'reconstructed_current_receipts':file_sha(recovered),'files':original+restored['files']}
            if len({r['file'] for r in merged['files']})!=len(merged['files']):raise ValueError('reconstructed source name already appears in another phase')
        atomic(stage/'damage-extra-sources.json',json.dumps(merged,ensure_ascii=False,indent=2).encode())

def install(stage,staging):
    """Finish a table-by-table handoff only after all expected files match."""
    stage=Path(stage);tmp=Path(staging);record=json.loads((tmp/"damage-extra-sources.json").read_text("utf8"))
    phase=record.get("phase","complete");moves=[];seen=set()
    if phase not in ("classes","named","complete"):raise ValueError(("unknown PC handoff",phase))
    for r in record["files"]:
        name=r["file"]
        if Path(name).name!=name or name in seen or not name.startswith("damage-") or not name.endswith(".sqlite3"):raise ValueError(name)
        if phase=="classes" and r["origin"]=="named" or phase=="named" and r["origin"]!="named":raise ValueError((phase,name))
        seen.add(name)
        path=tmp/name;ready=stage/name
        if ready.is_file() and file_sha(ready)==r["sha256"]:continue
        if not path.is_file() or path.stat().st_size!=r["size"] or file_sha(path)!=r["sha256"]:
            raise ValueError(("unverified source shard",name))
        moves.append((path,ready))
    for src,dest in moves:os.replace(src,dest)
    merged=record
    if phase!="complete":
        part=stage/("damage-pc-"+phase+"-sources.json")
        atomic(part,json.dumps(record,ensure_ascii=False,indent=2).encode())
        parts={}
        for name in ("classes","named"):
            f=stage/("damage-pc-"+name+"-sources.json")
            if f.is_file():parts[name]=json.loads(f.read_bytes())
        merged={"schema":2,"host":"NERO-PC","phase":"complete" if len(parts)==2 else phase,
                "source_signatures":{name:p.get("signature") for name,p in parts.items()},
                "files":[r for p in parts.values() for r in p["files"]]}
        if len({r["file"] for r in merged["files"]})!=len(merged["files"]):raise ValueError("overlapping class and named source assets")
        for prev,p in parts.items():
            if prev==phase:continue
            for item in p["files"]:
                f=stage/item["file"]
                if not f.is_file() or f.stat().st_size!=item["size"] or file_sha(f)!=item["sha256"]:
                    raise ValueError(("the other published phase no longer matches",prev,item["file"]))
    publish_combined(stage,merged)
    return record

def upload(folder):
    folder=Path(folder);manifest=folder/"damage-extra-sources.json";entries=json.loads(manifest.read_text("utf8"))["files"]
    from .page_transfer import LOCAL,final
    if (LOCAL/"transport-qualified.json").is_file():return final(folder)
    archive=BASE+"/"+STAGE+"/damage-work/pc-extra"
    subprocess.run([*SSH,"mkdir -p "+shlex.quote(archive)],check=True,capture_output=True)
    batch=[]
    descriptors=[*entries,{"file":manifest.name,"sha256":file_sha(manifest),"size":manifest.stat().st_size}]
    probe="""import sys,json,hashlib
from pathlib import Path
root=Path(sys.argv[1]);result={}
for item in json.load(sys.stdin):
 name=item['file'];final=root/name;part=root/(name+'.'+item['sha256'][:16]+'.part')
 if final.is_file() and final.stat().st_size==item['size'] and hashlib.file_digest(final.open('rb'),'sha256').hexdigest()==item['sha256']:
  result[name]='done'
 else:result[name]='reput' if part.is_file() and part.stat().st_size<=item['size'] else 'put'
print(json.dumps(result))"""
    cmd="python3 -c "+shlex.quote(probe)+" "+shlex.quote(archive)
    modes=json.loads(subprocess.check_output([*SSH,cmd],input=json.dumps(descriptors).encode()))
    for r in descriptors:
        name=r["file"];remote=archive+"/"+name
        # Resume only a temporary file; a changed local snapshot never replaces
        # a final source hash until the coordinator independently verifies it.
        if modes[name]=="done":continue
        temp=remote+"."+r["sha256"][:16]+".part"
        batch.extend((f'{modes[name]} "{(folder/name).resolve().as_posix()}" "{temp}"',f'rename "{temp}" "{remote}"'))
    if batch:subprocess.run(["sftp","-q","-b","-","-l","24576",*SSH[1:]],check=True,input=("\n".join(batch)+"\n").encode())
    call="from strength.damage.artifacts import install; print(len(install("+repr(STAGE)+","+repr(STAGE+"/damage-work/pc-extra")+")['files']))"
    subprocess.run([*SSH,"cd "+shlex.quote(BASE)+" && python3 -c "+shlex.quote(call)],check=True)

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser();p.add_argument("--work",type=Path,required=True);p.add_argument("--export",type=Path,required=True);p.add_argument("--ship",action="store_true")
    a=p.parse_args();result=snapshot(a.work,a.export)
    if a.ship:upload(a.export)
    print(json.dumps(result,ensure_ascii=False))
