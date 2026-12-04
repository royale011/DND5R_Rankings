"""Deploy and corroborate a content-addressed selector beside the unchanged numerical worker."""
import argparse
import gzip
import io
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
import zipfile
from broker import Staging,canon,digest
from flow import install,run
from production import dump,stamp
from stable_choices import qualified

HERE=Path(__file__).resolve().parent
FILES=("indexed_launcher.py","stable_choices.py","choice-order-controls.json")


def immutable(path,data):
    if path.is_file():
        if path.read_bytes()!=data:raise ValueError(("existing signed material differs",path))
        return
    with NamedTemporaryFile(dir=path.parent,delete=False) as fp:
        fp.write(data)
        temp=Path(fp.name)
    os.replace(temp,path)


def pack(work):
    if not qualified():raise ValueError("no qualified class levels")
    members={n:(HERE/n).read_bytes() for n in FILES}
    manifest=canon({k:digest(v) for k,v in members.items()})
    tag=digest(manifest)
    members["cohort-manifest.json"]=manifest
    dest=work/"selection-packages"/tag
    src=dest/"root"
    src.mkdir(parents=True,exist_ok=True)
    buffer=io.BytesIO()
    with zipfile.ZipFile(buffer,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name,data in sorted(members.items()):
            p=src/name
            immutable(p,data)
            f=zipfile.ZipInfo(name,(1980,1,1,0,0,0));f.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(f,data,compresslevel=6)
    immutable(dest/"worker.zip",buffer.getvalue())
    return dest


def check(work,base,package,folder):
    prior=json.loads((folder/"receipt.json").read_bytes())
    card=json.loads(gzip.decompress((folder/"input.json.gz").read_bytes()))
    if (card["cls"],card["lv"]) not in qualified(package/"root/choice-order-controls.json"):
        raise ValueError("requested control is outside the accelerator's authorized pairs")
    dest=work/"selection-checks"/package.name/card["hash"]
    dest.mkdir(parents=True,exist_ok=True)
    if (dest/"receipt.json").is_file():return json.loads((dest/"receipt.json").read_bytes())
    journal=Staging(dest/"accepted.sqlite3")
    try:
        stats,reply=run(card,base,journal,1200,oracle=prior["remote"]["answer"],accelerator=package.name)
    finally:
        journal.db.close()
    recorded=folder/"staged.sqlite3"
    import sqlite3,zlib
    db=sqlite3.connect(recorded.resolve().as_uri()+"?mode=ro",uri=True)
    try:
        values=json.loads(zlib.decompress(db.execute("SELECT payload FROM leases WHERE h=?",(card["hash"],)).fetchone()[0]))
    finally:db.close()
    if canon(values)!=canon(reply["payload"]):raise ValueError("accelerated FLOW result differs from the original return")
    out={"key":prior["key"],"base":base.name,"accelerator":package.name,"original_projection":prior["remote"]["answer"],
         "actual":stats["answer"],"retained":len(values["retained"]),"party_changed":values["amended"] is not None,
         "old_worker_cpu":prior["remote"]["worker"]["cpu"],"new_worker_cpu":stats["worker"]["cpu"],
         "roundtrip":stats["elapsed"],"quoted":stats["queried"],"original_action_order":digest(canon(values["retained"])),
         "utc":stamp()}
    dump(dest/"receipt.json",out)
    return out


def activate(work,base,package):
    checks=[json.loads(f.read_bytes()) for f in (work/"selection-checks"/package.name).glob("*/receipt.json")]
    if (len(checks)<2 or not any(o["party_changed"] for o in checks) or not any(o["key"]["own"] for o in checks)
            or not any(o["old_worker_cpu"]>10 and o["new_worker_cpu"]<.85*o["old_worker_cpu"] for o in checks)
            or any(o["actual"]!=o["original_projection"] or o["base"]!=base.name for o in checks)):
        raise ValueError("the FLOW benefit, changed party choice and whole projections have not all been confirmed")
    record={"utc":stamp(),"base":base.name,"accelerator":package.name,
            "proof_sha":digest((package/"root/choice-order-controls.json").read_bytes()),"checks":checks}
    dump(work/"selection-active.json",record)
    return record


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("work",type=Path)
    p.add_argument("base",type=Path)
    p.add_argument("--install",action="store_true")
    p.add_argument("--check",type=Path)
    p.add_argument("--activate",action="store_true")
    a=p.parse_args()
    d=pack(a.work)
    if a.install:print("installed",install(d),d.name,flush=True)
    if a.check:print(json.dumps(check(a.work,a.base,d,a.check),ensure_ascii=False),flush=True)
    if a.activate:print(json.dumps(activate(a.work,a.base,d),ensure_ascii=False),flush=True)
    if not a.install and not a.check and not a.activate:print(d.name)
