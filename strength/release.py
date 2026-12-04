"""Content-addressed releases. A reader materialises only the SQLite shards it needs."""
from __future__ import annotations

import fnmatch
import hashlib
import json
import os
import sqlite3
import tempfile
import zlib
from pathlib import Path

from . import SCHEMA_VERSION
from .storage import PUBLIC,ROOT,atomic_bytes,checksum,current_release,write_json


BLOCK=32*1024**2
SCORE_FILES=('baseline.sqlite3','score-basis.sqlite3','explanations.sqlite3','score-update.sqlite3')


def _name(value):
    if not value or value in ('.','..') or Path(value).name!=value or '/' in value or '\\' in value:
        raise ValueError(('not a release file name',value))
    return value


def _object_path(root,key):
    if len(key)!=64 or any(c not in '0123456789abcdef' for c in key):raise ValueError('invalid object digest')
    return root/'objects'/key[:2]/(key+'.zlib')


def _read_object(path, key):
    decoder=zlib.decompressobj()
    raw=decoder.decompress(path.read_bytes(),BLOCK+1)
    if len(raw)>BLOCK or decoder.unconsumed_tail or decoder.unused_data or not decoder.eof or hashlib.sha256(raw).hexdigest()!=key:
        raise ValueError(('invalid measurement object',key))
    return raw


def _pack_file(path,root,verified):
    whole=hashlib.sha256();parts=[];size=0
    before=path.stat()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(BLOCK),b''):
            whole.update(block);size+=len(block);key=hashlib.sha256(block).hexdigest();dest=_object_path(root,key)
            if key not in verified:
                if dest.exists():_read_object(dest,key)
                else:atomic_bytes(dest,zlib.compress(block,3))
                verified.add(key)
            parts.append(key)
    after=path.stat()
    if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns) or after.st_size!=size:
        raise ValueError(('source changed during publication',path.name))
    return {'sha256':whole.hexdigest(),'bytes':size,'objects':parts}


def _freeze(path):
    if path.suffix!='.sqlite3':return
    wal=Path(str(path)+'-wal')
    if wal.exists() and wal.stat().st_size:
        db=sqlite3.connect(path,timeout=30)
        try:
            if db.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone()[0]:
                raise ValueError(('a writer still owns this shard',path.name))
        finally:db.close()


def declared_files(stage):
    """Include compressed evidence cited by the domain manifests, alongside their SQLite shards."""
    required={}
    def require(manifest,file,expected):
        file=_name(file)
        if not isinstance(expected,str) or len(expected)!=64 or any(c not in '0123456789abcdef' for c in expected):
            raise ValueError(('Invalid declared measurement digest',manifest,file))
        if file in required and required[file]!=expected:raise ValueError(('Domain manifests disagree',file))
        required[file]=expected
    for name in ('resource-manifest.json','function-manifest.json','damage-13-base-ready.json',
                 'damage-class-ready.json','damage-manifest.json'):
        path=stage/name
        if not path.is_file():continue
        source=json.loads(path.read_bytes())
        for group in ('files','evidence_files'):
            for file,expected in source.get(group,{}).items():
                require(name,file,expected)
        if name=='damage-13-base-ready.json':
            for file,product in source['products'].items():require(name,file,product['sha256'])
        if name in ('damage-class-ready.json','damage-manifest.json') and source.get('complete'):
            require(name,'damage-personal-changes.csv.gz',source['personal_changes_sha256'])
            for file,expected in source['source_manifest']['control_files'].items():require(name,file,expected)
        require(name,name,checksum(path))
    return required


def publish(stage:Path, version:str, *, root:Path=PUBLIC, verification:dict, names=None, activate=True):
    version=_name(version)
    if verification.get('complete') is not True:raise ValueError('Publication requires an explicit complete verification receipt')
    if activate and verification.get('kind') in ('historical-migration','verified-parent-slice','independent-named-builds','object-transfer'):
        raise ValueError('The active public edition needs the full current roster')
    required=declared_files(stage) if names is None else {}
    files=sorted(set(names)) if names is not None else sorted(set(required)|{
        p.name for p in stage.iterdir() if p.is_file() and not p.name.startswith('.') and '-sample.' not in p.name
        and (p.suffix in ('.sqlite3','.json') or p.name.startswith('public-scope') and p.suffix=='.csv')
        and p.name!='release.json'})
    if not files:raise ValueError('There are no numeric artifacts to publish')
    details={};verified=set()
    for name in files:
        p=stage/_name(name);_freeze(p);details[name]=_pack_file(p,root,verified)
        if name in required and details[name]['sha256']!=required[name]:
            raise ValueError(('A numerical input differs from its signed domain manifest',name))
    doc={'version':version,'schema':SCHEMA_VERSION,'verification':verification,'files':details}
    manifest=root/'releases'/version/'release.json'
    if manifest.exists() and json.loads(manifest.read_text('utf8'))!=doc:
        raise ValueError(('the release name already identifies other bytes',version))
    write_json(manifest,doc)
    if activate:write_json(root/'current.json',{'release':version,'manifest_sha256':checksum(manifest)})
    return manifest


def _restore(root,dest,record):
    dest.parent.mkdir(parents=True,exist_ok=True);whole=hashlib.sha256();size=0
    with tempfile.NamedTemporaryFile(dir=dest.parent,prefix='.'+dest.name+'-',delete=False) as f:
        tmp=Path(f.name)
    try:
        with tmp.open('wb') as f:
            for key in record['objects']:
                raw=_read_object(_object_path(root,key),key)
                f.write(raw);whole.update(raw);size+=len(raw)
        if whole.hexdigest()!=record['sha256'] or size!=record['bytes']:raise ValueError(('incomplete shard',dest.name))
        try:
            os.replace(tmp,dest)
        except PermissionError:
            # On Windows another reader may already have installed and opened this shard.
            if not dest.is_file() or dest.stat().st_size!=size or checksum(dest)!=record['sha256']:
                raise
    finally:tmp.unlink(missing_ok=True)


def hydrate(root:Path=PUBLIC, patterns=SCORE_FILES, *, version=None, destination=None, deep=False):
    released=current_release(root) if version is None else root/'releases'/_name(version)
    manifest=released/'release.json';doc=json.loads(manifest.read_text('utf8'));manifest_sha=checksum(manifest)
    if doc['schema']!=SCHEMA_VERSION:raise ValueError(('unsupported measurement schema',doc['schema']))
    if _name(doc['version'])!=released.name:raise ValueError('The release name disagrees with its manifest')
    # Keep private and public materialisations under their respective source roots.
    destination=Path(destination) if destination else root/'local'/doc['version']
    destination.mkdir(parents=True,exist_ok=True)
    receipt_file=destination/'local-state.json'
    try:installed=json.loads(receipt_file.read_text('utf8'))
    except FileNotFoundError:installed={}
    if installed.get('manifest')!=manifest_sha:installed={'manifest':manifest_sha,'files':{}}
    for name,r in doc['files'].items():
        if not any(fnmatch.fnmatchcase(name,p) for p in patterns):continue
        path=destination/_name(name);mark=installed['files'].get(name,{})
        if path.exists() and path.stat().st_size==r['bytes']:
            if not deep and mark.get('sha256')==r['sha256'] and mark.get('mtime')==path.stat().st_mtime_ns:continue
            matches=checksum(path)==r['sha256']
        else:matches=False
        if not matches:_restore(root,path,r)
        installed['files'][name]={'sha256':r['sha256'],'mtime':path.stat().st_mtime_ns}
    write_json(receipt_file,installed)
    if not (destination/'release.json').is_file() or checksum(destination/'release.json')!=manifest_sha:
        atomic_bytes(destination/'release.json',manifest.read_bytes())
    return destination
