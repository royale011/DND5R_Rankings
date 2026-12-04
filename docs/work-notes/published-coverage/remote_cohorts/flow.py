"""Authenticated foreground transport; never writes to a live scoring store."""
import argparse
import json
import os
from pathlib import Path,PurePosixPath
import re
import shlex
import subprocess
import sys
import time

from broker import Staging, digest, replay
from capsule import ROOT,prepare

REL = "docs/work-notes/published-coverage/remote_cohorts/worker.py"


def endpoint():
    local = Path(os.environ.get("DND5R_COHORT_ENDPOINT",ROOT/"tmp/published-coverage/remote-cohort/endpoint.json"))
    conf = json.loads(local.read_bytes())
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_-]*@[A-Za-z0-9][A-Za-z0-9.:-]*",conf["target"]):
        raise ValueError("invalid signed SSH host")
    home,quota = PurePosixPath(conf["home"]),PurePosixPath(conf["cpu_lease"])
    if not home.is_absolute() or ".." in quota.parts or not quota.is_relative_to(home/".cache") or quota.name!="cpu_lease.py":
        raise ValueError("invalid CPU lease program")
    return conf


def leased(*args):
    conf=endpoint()
    return ["ssh","-T","-o","BatchMode=yes","-o","StrictHostKeyChecking=yes","-o","ConnectTimeout=6",
            "-o","ServerAliveInterval=15","-o","ServerAliveCountMax=3",conf["target"],
            shlex.join(["env","OPENBLAS_NUM_THREADS=1","OMP_NUM_THREADS=1","MKL_NUM_THREADS=1",
                        "python3",conf["cpu_lease"],"exec","1","--",*args])]


INSTALL = """
import hashlib, io, json, os, sys, tempfile, zipfile
from pathlib import Path, PurePosixPath
os.umask(0o077)
sha=lambda b:hashlib.sha256(b).hexdigest()
tag, archive_sha=sys.argv[1:]
if len(tag)!=64 or any(c not in '0123456789abcdef' for c in tag):
    raise ValueError('unknown bundle id')
raw=sys.stdin.buffer.read(5*1024*1024+1)
if len(raw)>5*1024*1024 or sha(raw)!=archive_sha:
    raise ValueError('wrong archive')
base=Path.home()/'.cache/dnd5r-remote-cohorts';base.mkdir(exist_ok=True,parents=True)
dest=base/tag
with zipfile.ZipFile(io.BytesIO(raw)) as z:
    wire=z.read('cohort-manifest.json')
    if sha(wire)!=tag:raise ValueError('wrong module manifest')
    manifest=json.loads(wire)
    if len(manifest)>100 or set(z.namelist())!=set(manifest)|{'cohort-manifest.json'}:
        raise ValueError('invalid module inventory')
    if not dest.exists():
        with tempfile.TemporaryDirectory(dir=base) as tmp:
            staged=Path(tmp)/'src';staged.mkdir()
            for name,h in manifest.items():
                rel=PurePosixPath(name)
                if rel.is_absolute() or '..' in rel.parts or rel.suffix not in ('.py','.cpp') and name!='choice-order-controls.json':
                    raise ValueError('invalid member')
                data=z.read(name)
                if sha(data)!=h:raise ValueError(name)
                file=staged/rel;file.parent.mkdir(parents=True,exist_ok=True);file.write_bytes(data)
            (staged/'cohort-manifest.json').write_bytes(wire)
            staged.rename(dest)
    if (dest/'cohort-manifest.json').read_bytes()!=wire:raise ValueError('changed destination')
    for name,h in manifest.items():
        if sha((dest/name).read_bytes())!=h:raise ValueError(('installed code hash mismatch',name))
print(tag)
"""


def install(release):
    tag = release.name
    if not re.fullmatch("[0-9a-f]{64}",tag):
        raise ValueError("release must be a named content-addressed directory")
    archive = (release/"worker.zip").read_bytes()
    out = subprocess.run(leased("timeout","10s","python3","-I","-B","-S","-c",INSTALL,tag,digest(archive)),
                         input=archive,capture_output=True,timeout=120)
    if out.returncode or out.stdout.strip().decode() != tag:
        raise RuntimeError(("could not install verified worker",out.returncode,out.stderr.decode(errors="replace")[-1000:]))
    return len(archive)


def run(card, release, journal, seconds, oracle=None, cold_sampler=None,accelerator=None):
    tag = release.name
    manifest = (release/"root/cohort-manifest.json").read_bytes()
    if tag != digest(manifest) or not 1 <= seconds <= 3600:
        raise ValueError("release or run duration does not match this job")
    root = str(PurePosixPath(endpoint()["home"])/".cache/dnd5r-remote-cohorts"/tag)
    if accelerator is not None:
        if not re.fullmatch("[0-9a-f]{64}",accelerator):raise ValueError("invalid selection package identity")
        addon=str(PurePosixPath(root).parent/accelerator/"indexed_launcher.py")
        entry=[addon,root,accelerator]
    else:entry=[root+"/"+REL,root]
    cmd = leased("timeout","--kill-after=2s",f"{seconds}s","python3","-I","-B","-S","-X","utf8",*entry)
    return replay(cmd,card,journal,code=tag,oracle=oracle,cold_sampler=cold_sampler,lifetime=seconds+120,accelerator=accelerator)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("release",type=Path)
    p.add_argument("--install",action="store_true")
    p.add_argument("--identity")
    p.add_argument("--level",type=int)
    p.add_argument("--option")
    p.add_argument("--lane")
    p.add_argument("--paid",action="store_true")
    p.add_argument("--journal",type=Path)
    p.add_argument("--receipt",type=Path)
    p.add_argument("--seconds",type=int,default=30)
    p.add_argument("--oracle")
    a = p.parse_args()
    start = time.perf_counter()
    uploaded = install(a.release) if a.install else 0
    installed = time.perf_counter()-start
    if a.identity:
        if not all((a.level,a.option,a.lane,a.journal,a.receipt)):
            p.error("a measured run needs a complete card, journal and receipt")
        card = prepare(a.identity,a.level,a.option,a.lane,a.paid)
        ready = time.perf_counter()
        store = Staging(a.journal)
        try:
            stats,result = run(card,a.release,store,a.seconds,a.oracle)
        finally:
            store.db.close()
        stats.update(package_bytes=uploaded, install_wall=installed, card_wall=ready-start-installed,
                     total_seconds=time.perf_counter()-start,h=card["hash"],code=a.release.name,
                     identity=card["who"],lv=card["lv"],option=card["option"],lane=card["lane"])
        a.receipt.parent.mkdir(parents=True,exist_ok=True)
        a.receipt.write_text(json.dumps(stats,ensure_ascii=False,indent=2),encoding="utf8")
        print(json.dumps(stats,ensure_ascii=False))
    elif not a.install:
        p.error("install or measure a fixed card")
