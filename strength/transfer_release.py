"""Copy only new compressed blocks between two complete local archives, retaining their immutable predecessors."""
from __future__ import annotations
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import tarfile
import tempfile
import zlib

BLOCK=32*1024*1024

def sha(data):return hashlib.sha256(data).hexdigest()
def key(x):
    if len(x)!=64 or any(c not in '0123456789abcdef' for c in x):raise ValueError('Invalid block name')
    return x
def tag(x):
    if not x or not all(c.isascii() and (c.isalnum() or c in '._-') for c in x) or x in ('.','..'):raise ValueError('Invalid edition')
    return x
def blocks(d):return {key(k) for f in d['files'].values() for k in f['objects']}
def obj(root,k):return root/'objects'/key(k)[:2]/(k+'.zlib')
def raw(data,k):
    d=zlib.decompressobj();b=d.decompress(data,BLOCK+1)
    if not d.eof or d.unused_data or d.unconsumed_tail or len(b)>BLOCK or sha(b)!=k:raise ValueError(('Invalid content block',k))
    return b
def put(path,blob):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(prefix='.transfer-',dir=path.parent,delete=False) as f:
        f.write(blob);f.flush();os.fsync(f.fileno());temporary=Path(f.name)
    try:os.replace(temporary,path)
    finally:temporary.unlink(missing_ok=True)
def manifest(root,name):return root/'releases'/tag(name)/'release.json'

def pack(root,parent,edition,dest):
    root,dest=Path(root),Path(dest)
    old=manifest(root,parent).read_bytes();doc=manifest(root,edition).read_bytes();new=json.loads(doc)
    if new['verification']['revision']['parent_manifest_sha256']!=sha(old):raise ValueError('Not a direct verified revision')
    needed=sorted(blocks(new)-blocks(json.loads(old)));dest.parent.mkdir(parents=True,exist_ok=True)
    with tarfile.open(dest,'w') as tar:
        def add(name,data):
            entry=tarfile.TarInfo(name);entry.size=len(data);tar.addfile(entry,io.BytesIO(data))
        add('release.json',doc)
        for k in needed:
            data=obj(root,k).read_bytes();raw(data,k);add(k+'.zlib',data)
    return {'edition':edition,'parent':parent,'new_blocks':len(needed),'bytes':dest.stat().st_size,'manifest_sha256':sha(doc)}

def install(root,bundle,expected):
    root=Path(root);pointer=root/'current.json'
    with tarfile.open(bundle,'r:') as tar:
        items=tar.getmembers();index={e.name:e for e in items}
        if len(index)!=len(items) or any(not e.isfile() for e in items):raise ValueError('Unexpected transfer entry')
        if index['release.json'].size>32*1024*1024:raise ValueError('Oversized manifest')
        data=tar.extractfile('release.json').read()
        if sha(data)!=key(expected):raise ValueError('Transferred release does not match the requested manifest')
        new=json.loads(data);version=tag(new['version']);rev=new['verification']['revision'];parent=tag(rev['parent'])
        if not new['verification']['complete']:raise ValueError('Incomplete release')
        oldraw=manifest(root,parent).read_bytes();old=json.loads(oldraw)
        if sha(oldraw)!=rev['parent_manifest_sha256']:raise ValueError('This computer has a different parent manifest')
        old_pointer=json.loads(pointer.read_bytes())
        if (old_pointer['release'],old_pointer['manifest_sha256']) not in ((parent,sha(oldraw)),(version,expected)):
            raise ValueError('The active edition is neither the named parent nor this revision')
        wanted=blocks(new)-blocks(old)
        if set(index)!={'release.json',*(k+'.zlib' for k in wanted)}:raise ValueError('Increment incomplete')
        for k in sorted(wanted):
            e=index[k+'.zlib']
            if e.size>BLOCK+65536:raise ValueError('Oversized compressed block')
            incoming=tar.extractfile(e).read();raw(incoming,k);path=obj(root,k)
            if path.exists():raw(path.read_bytes(),k)
            else:put(path,incoming)
    if set(old['files'])-set(new['files']):raise ValueError('Revision dropped historic archive entries')
    changed={n for n,r in new['files'].items() if r!=old['files'].get(n)}
    if changed!=set(rev['changed_files']):raise ValueError('The change list disagrees with the archive')
    for n in sorted(changed):
        r=new['files'][n];h=hashlib.sha256();sz=0
        for k in r['objects']:
            b=raw(obj(root,k).read_bytes(),k);h.update(b);sz+=len(b)
        if (sz,h.hexdigest())!=(r['bytes'],r['sha256']) or r['sha256']!=rev['changed_files'][n]:raise ValueError(('Incorrect restored file',n))
    for k in blocks(new):
        if not obj(root,k).is_file():raise FileNotFoundError(('Existing archive block is absent',k))
    destination=manifest(root,version)
    if destination.exists() and destination.read_bytes()!=data:raise ValueError('Immutable edition already names different data')
    if not destination.exists():put(destination,data)
    put(pointer,(json.dumps({'manifest_sha256':expected,'release':version},sort_keys=True,indent=2)+'\n').encode())
    return {'edition':version,'parent':parent,'new_blocks':len(wanted),'changed_files_verified':len(changed),'active_manifest':expected,
            'parent_manifest_preserved':manifest(root,parent).read_bytes()==oldraw}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('mode',choices=('pack','install'));p.add_argument('--root',type=Path,required=True)
    p.add_argument('--bundle',type=Path,required=True);p.add_argument('--parent');p.add_argument('--edition');p.add_argument('--expected');a=p.parse_args()
    print(json.dumps(pack(a.root,a.parent,a.edition,a.bundle) if a.mode=='pack' else install(a.root,a.bundle,a.expected),ensure_ascii=False))
