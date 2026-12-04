"""Keep the previous physical input generation addressable while the new scores are published."""
import csv
import hashlib
import io
import json
import os
import shutil
import tempfile
from contextlib import ExitStack,contextmanager
from pathlib import Path
from zipfile import ZipFile,ZipInfo,ZIP_STORED,ZIP_DEFLATED
from library import HERE,read,write_bytes
from run_trial import digest

PHYSICAL="release-2026-12-01-predecessor.zip"
SCORES="release-2026-12-01-predecessor-scores.zip"


def archive_members(target,old,names):
    names=set(names)
    if target.exists():
        with ZipFile(target) as z:
            contained=set(z.namelist())
            for name in contained:
                if Path(name).name!=name or not (old/name).is_file():raise ValueError(("unexpected previous member",name))
                with z.open(name) as f:
                    if hashlib.file_digest(f,"sha256").hexdigest()!=digest(old/name):raise ValueError(("different predecessor source",name))
            if names<=contained:return target
            names|=contained
    with tempfile.NamedTemporaryFile(dir=target.parent,delete=False) as f:pending=Path(f.name)
    try:
        with ZipFile(pending,"w",allowZip64=True) as z:
            for n in sorted(names):
                if Path(n).name!=n:raise ValueError(("unexpected predecessor path",n))
                info=ZipInfo(n,(2026,12,1,0,0,0))
                info.compress_type=ZIP_STORED if n.endswith((".gz",".zip")) else ZIP_DEFLATED
                with (old/n).open("rb") as source,z.open(info,"w") as stream:shutil.copyfileobj(source,stream)
        with ZipFile(pending) as z:
            for n in names:
                with z.open(n) as f:
                    if hashlib.file_digest(f,"sha256").hexdigest()!=digest(old/n):raise ValueError(("previous archive write differed",n))
        os.replace(pending,target)
    finally:pending.unlink(missing_ok=True)
    return target


def physical(old):
    # These form the SCC adjustment's explicitly hashed input, including
    # counterfactuals, EX findings and deployment receipts.
    assets={r["产物"]:r["SHA256"] for r in read(old/"release-files.csv") if r["产物"].startswith("dpr-")}
    original=json.loads((old/"dpr-run.json").read_text("utf8"))
    for n,h in original["sha256"].items():
        if Path(n).name!=n or n in assets and assets[n]!=h:raise ValueError(("inconsistent previous physical source",n))
        assets[n]=h
        if not (old/n).exists():
            if digest(HERE/n)!=h:raise ValueError(("physical attachment already changed",n))
            shutil.copyfile(HERE/n,old/n)
    if any(digest(old/n)!=h for n,h in assets.items()):raise ValueError("previous physical input hash mismatch")
    return archive_members(HERE/PHYSICAL,old,{"release-files.csv",*assets})


def finish(old,updated):
    main=physical(old)
    with ZipFile(main) as z:already=set(z.namelist())
    changed={p.name for p in updated if p.name not in already and (old/p.name).is_file() and digest(old/p.name)!=digest(p)}
    return main,([archive_members(HERE/SCORES,old,changed)] if changed else [])


@contextmanager
def open_archives(release):
    with ExitStack() as stack:
        archives=[stack.enter_context(ZipFile(HERE/n)) for n in [release["previous_archive"],*release.get("previous_supplements",[])]]
        members={}
        for archive in archives:
            for name in archive.namelist():
                if Path(name).name!=name or name in members:raise ValueError(("unexpected or repeated predecessor entry",name))
                members[name]=archive
        original=members["release-files.csv"].read("release-files.csv")
        if hashlib.sha256(original).hexdigest()!=release["previous_manifest"]:raise ValueError("previous manifest hash mismatch")
        yield members,original


def restore(release,destination):
    with open_archives(release) as (sources,_):
        for name,archive in sources.items():write_bytes(destination/name,archive.read(name))


def verify(release):
    with open_archives(release) as (sources,index):
        for r in csv.DictReader(index.decode("utf-8-sig").splitlines()):
            name=r["产物"]
            if name in sources:
                with sources[name].open(name) as f:actual=hashlib.file_digest(f,"sha256").hexdigest()
            else:actual=digest(HERE/name)
            if actual!=r["SHA256"]:raise ValueError(("previous release cannot be reconstructed",name))


def previous_rows(release,filename):
    with open_archives(release) as (sources,_):
        if filename in sources:
            with sources[filename].open(filename) as f:
                data=f.read()
            if filename.endswith(".gz"):
                import gzip
                data=gzip.decompress(data)
            return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
    return list(read(HERE/filename))


if __name__=="__main__":
    from parity_release import remember
    print(physical(remember()))
