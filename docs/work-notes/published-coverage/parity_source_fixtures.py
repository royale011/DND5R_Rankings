"""Preserve the published source amendments, their paid cards and the physical cases used by the final join."""
import argparse
import gzip
import hashlib
import json
import os
import tempfile
from pathlib import Path
from zipfile import ZipFile, ZIP_STORED, ZIP_DEFLATED, ZipInfo
from collections import defaultdict
from archive_inputs import render
from library import HERE,ROOT,TMP,write,write_bytes
from parity_inputs import WORK
from parity_obligations import verify_source_parent,source_manifest
from run_trial import digest


SOURCES=("ambuscade-turn","specialist-actions","parity-residual","warlord-pack-316-current","branch-personal-harm")
PACKAGES=("parity-measurement-fixtures.zip","parity-sampling.csv.gz","parity-source-fixtures.zip",
          "parity-source-fixtures.csv","warlord-pack-paid-cards.csv")


def source_files(directory):
    incidence=source_manifest(directory)
    scope=json.loads(incidence.read_text("utf8"))
    verify_source_parent(scope,incidence)
    files={directory/"affected.json",incidence,directory/"engine.json"}
    versions={directory,incidence.parent}
    if (incidence.parent/"incoming/engine.json").is_file():versions.add(incidence.parent/"incoming")
    for version in versions:
        files.add(version/"engine.json")
        for name in ("controls.json","plan.json","paid-cards.csv"):
            if (version/name).exists():files.add(version/name)
        files.update(f for f in (version/"engine").rglob("*") if f.is_file())
        files.update(f for f in (version/"inputs").rglob("*") if f.is_file())
    for population in (directory,*(directory/k for k in ("production","shelves","selective","early"))):
        if not population.is_dir():continue
        files.update(population.glob("level-*.json.gz"))
        files.update(f for name in ("world.json.gz","targets.json") if (f:=population/name).is_file())
    local=directory/"setting-damage"
    if local.is_dir():
        files.update(f for f in local.iterdir() if f.is_file())
    if directory.name=="branch-personal-harm":
        turns=directory/"turn-order/run.json";files.add(turns)
        turn_index=json.loads(turns.read_text("utf8"))
        for name,h in turn_index["inputsAndResults"].items():
            f=(directory/name).resolve();f.relative_to(directory.resolve())
            if digest(f)!=h:raise ValueError(("different companion confirmation",f))
            files.add(f)
        files.update(f for f in (turns.parent/"engine").rglob("*") if f.is_file())
        files.update(f for f in (directory/"early/batches").rglob("*") if f.is_file())
        for group in ("production","shelves"):
            for lv in (1,2):
                files.update((directory/group/"batches/full/standard").glob(f"harm*/level-{lv}.*"))
    for task in scope["tasks"]:
        f=(TMP/task["file"]).resolve()
        f.relative_to(directory.resolve())
        files.add(f)
        rec=f.with_name(f"level-{task['lv']}.receipt.json")
        if rec.is_file():files.add(rec)
    trials=directory/"controlled"
    if trials.exists():
        files.update((trials/"legacy").glob("level-*"))
        files.update((trials/"legacy-in").glob("level-*.json.gz"))
        files.add(trials/"ward-engine/ward_rolls.mjs")
    return sorted(files),scope


def freeze(destination):
    destination=destination.resolve();destination.mkdir(parents=True,exist_ok=True)
    out=destination/"parity-source-fixtures.zip"
    rows=[];ledger={};seen=set();external={}
    baseline=destination/"parity-measurement-fixtures.zip"
    with ZipFile(baseline) as stored:generations=json.loads(stored.read("manifest.json"))["levels"]
    original={h:[lv,k] for lv,populations in generations.items() for k,h in populations.items()}
    with tempfile.NamedTemporaryFile(dir=destination,delete=False) as f:pending=Path(f.name)
    try:
        with ZipFile(pending,"w",allowZip64=True) as z:
            for source in SOURCES:
                files,scope=source_files(TMP/source)
                for f in files:
                    path=f.resolve().relative_to(TMP.resolve()).as_posix()
                    sig=digest(f);ledger[path]=sig
                    if sig in original:
                        external[sig]=original[sig]
                    elif sig not in seen:
                        b=f.read_bytes()
                        if hashlib.sha256(b).hexdigest()!=sig:raise ValueError(("changed during archival",path))
                        info=ZipInfo("sha256/"+sig,(2026,12,2,0,0,0))
                        info.compress_type=ZIP_STORED if path.endswith(".gz") else ZIP_DEFLATED
                        z.writestr(info,b);seen.add(sig)
                selected=source_manifest(TMP/source)
                rows.append((source,len(scope["tasks"]),len(files),digest(selected),digest(selected.parent/"engine.json")))
            z.writestr(ZipInfo("manifest.json",(2026,12,2,0,0,0)),json.dumps(ledger,sort_keys=True).encode())
            z.writestr(ZipInfo("shared-participants.json",(2026,12,2,0,0,0)),json.dumps(
                {"archive":baseline.name,"sha256":digest(baseline),"levels":external},sort_keys=True).encode())
        verify(pending)
        os.replace(pending,out)
    finally:pending.unlink(missing_ok=True)
    write(destination/"parity-source-fixtures.csv",["补测","身份任务坐标","可恢复文件","任务清单SHA256","执行版本SHA256"],rows)
    write_bytes(destination/"warlord-pack-paid-cards.csv",(TMP/"warlord-pack-316-current/paid-cards.csv").read_bytes())
    return len(ledger),len(seen),len(external)


def verify(path,destination=None):
    def restore(names,data):
        if destination is None:return
        for name in names:
            target=(destination/name).resolve()
            target.relative_to(destination.resolve())
            if target.exists():
                if digest(target)!=hashlib.sha256(data).hexdigest():raise ValueError(("different existing source",target))
            else:
                target.parent.mkdir(parents=True,exist_ok=True)
                write_bytes(target,data)
    with ZipFile(path) as z:
        ledger=json.loads(z.read("manifest.json"))
        if {k.split("/",1)[0] for k in ledger}!=set(SOURCES):raise ValueError("incomplete source amendment archives")
        by_hash=defaultdict(list)
        for name,s in ledger.items():by_hash[s].append(name)
        shared=json.loads(z.read("shared-participants.json")) if "shared-participants.json" in z.namelist() else {}
        external=shared.get("levels",{})
        for s in by_hash.keys()-external.keys():
            with z.open("sha256/"+s) as f:
                if destination is None:
                    actual=hashlib.file_digest(f,"sha256").hexdigest()
                else:
                    data=f.read();actual=hashlib.sha256(data).hexdigest()
                    if actual==s:restore(by_hash[s],data)
                if actual!=s:raise ValueError(("different source fixture",s))
        if external:
            if set(external)-by_hash.keys() or Path(shared["archive"]).name!=shared["archive"]:
                raise ValueError("unexpected common participant pointer")
            companion=path.parent/shared["archive"]
            if digest(companion)!=shared["sha256"]:raise ValueError("common participant archive differs")
            with ZipFile(companion) as base:
                manifest=json.loads(base.read("manifest.json"))
                levels=defaultdict(list)
                for h,(lv,group) in external.items():levels[lv].append((group,h))
                for lv,cohorts in levels.items():
                    pool=base.read(f"levels/{lv}/cards.jsonl").splitlines()
                    shapes=json.loads(base.read(f"levels/{lv}/groups.json"))
                    for group,h in cohorts:
                        info=shapes[group];body=render(info["layout"],pool)
                        b=bytes.fromhex(info["header"])+gzip.compress(body,compresslevel=3,mtime=0)[10:]
                        if manifest["levels"][str(lv)][group]!=h or hashlib.sha256(b).hexdigest()!=h:
                            raise ValueError(("different shared character equipment or choices",group,lv))
                        restore(by_hash[h],b)
        for src in SOURCES:
            name=source_manifest(Path(src)).as_posix()
            scope=json.loads(z.read("sha256/"+ledger[name]))
            for row in scope["tasks"]:
                if Path(row["file"]).as_posix() not in ledger:raise ValueError(("missing amended observation",row))
    return len(ledger)


def evidence_key(root):
    files={HERE/name for name in ("archive_inputs.py","parity_fixtures.py","parity_source_fixtures.py","parity_obligations.py")}
    for cohort in ("production","shelves","selective"):
        area=root/cohort;complete=area/"batches/complete"
        files.update(area/f"level-{lv}.json.gz" for lv in range(1,21))
        files.update((area/"targets.json",area/"world.json.gz",complete/"engine.json"))
        runtime=json.loads((complete/"engine.json").read_text("utf8"))
        version=hashlib.sha256(json.dumps(runtime,sort_keys=True).encode()).hexdigest()[:18]
        files.update(root/"engines"/version/n for n in runtime)
        for r in complete.glob("*/*/level-*.receipt.json"):
            files.update((r,r.with_name(r.name.replace(".receipt.json",".json.gz"))))
    for source in SOURCES:files.update(source_files(TMP/source)[0])
    h=hashlib.sha256()
    for f in sorted(files):
        h.update(f.resolve().relative_to(ROOT).as_posix().encode("utf8")+b"\0"+digest(f).encode()+b"\n")
    return h.hexdigest()


def ensure_archives(root,destination):
    from parity_fixtures import make_inputs
    destination=destination.resolve();destination.mkdir(parents=True,exist_ok=True)
    marker=destination/"parity-archive-provenance.json"
    sources=evidence_key(root)
    if marker.exists():
        cached=json.loads(marker.read_text("utf8"))
        if cached.get("source")==sources and set(cached["outputs"])==set(PACKAGES) and all(
                (destination/n).exists() and digest(destination/n)==h for n,h in cached["outputs"].items()):
            return cached
    make_inputs(root,destination)
    totals=freeze(destination)
    if evidence_key(root)!=sources:raise ValueError("a source changed while preserving the paired studies")
    result={"source":sources,"supplementalFiles":totals[0],"uniqueStored":totals[1],"sharedParticipantFiles":totals[2],
            "outputs":{n:digest(destination/n) for n in PACKAGES}}
    write_bytes(marker,json.dumps(result,sort_keys=True,indent=2).encode("utf8"))
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("action",choices=("all","freeze","verify","restore"))
    p.add_argument("--output",type=Path,default=WORK/"results")
    p.add_argument("--restore-to",type=Path);args=p.parse_args()
    if args.action=="restore" and args.restore_to is None:p.error("supply the destination for retrieved inputs")
    if args.action=="all":print(ensure_archives(WORK,args.output))
    elif args.action=="freeze":print(freeze(args.output))
    else:print(verify(args.output/"parity-source-fixtures.zip",args.restore_to if args.action=="restore" else None))
