"""Resolve canonical source paths and Git blobs at the checked-out publication revision."""
from functools import lru_cache
from pathlib import Path
import subprocess,hashlib
VENDORS=('5etools-src','5etools-cn','5etools-homebrew','5etools-unearthed-arcana','DND5e_chm','DND2014_legacy')
@lru_cache(maxsize=24)
def tree(repo,revision):
    p=Path(repo);raw=subprocess.check_output(['git','-C',str(p),'ls-tree','-rz',revision])
    result={}
    for line in raw.split(b'\0'):
        if not line:continue
        meta,rel=line.split(b'\t',1);_,kind,sha=meta.split(b' ')
        if kind==b'blob':result[rel.decode('utf8')]=sha.decode('ascii')
    return result
@lru_cache(maxsize=8)
def working_tree(repo):
    r=Path(repo);revision=subprocess.check_output(['git','-C',str(r),'rev-parse','HEAD']).decode('ascii').strip()
    return tree(r,revision)
def committed(repo,path):
    repo=Path(repo);return Path(path).relative_to(repo).as_posix() in working_tree(str(repo.resolve()))
def check_files(root,source_hashes,revisions):
    root=Path(root);blobs={};normalized=[];errors=[]
    for rel,h in source_hashes.items():
        prefix,_,name=rel.partition('/')
        if prefix not in VENDORS:continue
        expect=tree(str((root/prefix).resolve()),revisions[prefix]).get(name)
        if not expect:errors.append((rel,'missing from locked revision'));continue
        b=(root/rel).read_bytes()
        if hashlib.sha256(b).hexdigest()!=h:errors.append((rel,'read bytes changed'));continue
        obj=lambda data:hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
        if obj(b)!=expect:
            if b'\r\n' not in b or obj(b.replace(b'\r\n',b'\n'))!=expect:errors.append((rel,'source bytes do not match locked Git blob'));continue
            normalized.append(rel)
        blobs[rel]=expect
    if errors:raise ValueError(('unverifiable publication inputs',len(errors),errors[:12]))
    return dict(blobs=blobs,working_CRLF_same_LF_Git_blob=normalized)
