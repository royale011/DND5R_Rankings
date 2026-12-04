"""Lossless archive of the three measured character populations and the exact scenario executables."""
import argparse
import gzip
import hashlib
import json
import os
import tempfile
import zipfile
from pathlib import Path
from library import HERE,TMP
from release_manifest import STAGES

GROUPS=('frozen','production','shelves','final-production','final-shelves','spell-growth','valda-selective','arcane-order-surge')
ARCHIVE=HERE/'measurement-fixtures.zip'

def encode(data):
    return json.dumps(data,ensure_ascii=False,separators=(',',':')).encode('utf8')
def hashbytes(data):
    return hashlib.sha256(data).hexdigest()
def member(out,name,data):
    info=zipfile.ZipInfo(name,(2026,12,1,0,0,0))
    info.compress_type=zipfile.ZIP_DEFLATED
    out.writestr(info,data,compresslevel=6)
def name(lv):return f'level-{lv}.json.gz'
def render(layout,pool):
    fields=[]
    for key,value in layout.items():
        body=b'['+b','.join(pool[i] for i in value)+b']' if key=='profiles' else encode(value)
        fields.append(encode(key)+b':'+body)
    return b'{'+b','.join(fields)+b'}'

def freeze(root,archive):
    digest={};engine={}
    for _,group,label in STAGES:
        p=root/group/'batches'/label
        for r in p.glob('*/*/level-*.receipt.json'):
            job=json.loads(r.read_text('utf8'))['job'];engine[job['engine']]=True
    sources={'groups':GROUPS,'levels':{},'worlds':{},'targets':{},'engines':{},'study_rules':{}}
    with tempfile.NamedTemporaryFile(dir=archive.parent,delete=False) as temp:
        pending=Path(temp.name)
    try:
        with zipfile.ZipFile(pending,'w') as out:
            for group in GROUPS:
                world=(root/group/'world.json.gz').read_bytes();h=hashbytes(world)
                if h not in digest:
                    member(out,'worlds/'+h,world);digest[h]=True
                sources['worlds'][group]=h
                target=(root/group/'targets.json').read_bytes();th=hashbytes(target)
                if th not in digest:
                    member(out,'targets/'+th,target);digest[th]=True
                sources['targets'][group]=th
            for lv in range(1,21):
                pool=[];seen={};meta={}
                for group in GROUPS:
                    original=root/group/name(lv)
                    if group=='spell-growth' and not original.is_file():continue
                    raw=original.read_bytes()
                    expanded=gzip.decompress(raw);doc=json.loads(expanded)
                    # Compact only profiles with byte-identical JSON and preserve every original draw index, weight and field order.
                    slots=[]
                    for v in doc['profiles']:
                        key=encode(v)
                        if key not in seen:
                            seen[key]=len(pool);pool.append(key)
                        slots.append(seen[key])
                    doc['profiles']=slots
                    meta[group]={'layout':doc,'sha256':hashbytes(raw),'plain':hashbytes(expanded),'header':raw[:10].hex()}
                    source_payload=render(doc,pool)
                    regenerated=raw[:10]+gzip.compress(source_payload,3,mtime=0)[10:]
                    if regenerated!=raw:
                        literal=group+'/'+name(lv);member(out,'literal/'+literal,raw);meta[group]['literal']=literal
                member(out,f'level/{lv}/profiles.jsonl',b'\n'.join(pool))
                member(out,f'level/{lv}/groups.json',encode(meta))
                sources['levels'][str(lv)]={k:v['sha256'] for k,v in meta.items()}
            for ident in sorted(engine):
                tree=root/'engines'/ident
                paths={p.relative_to(tree).as_posix():hashbytes(p.read_bytes()) for p in sorted(tree.rglob('*')) if p.is_file()}
                if hashbytes(json.dumps(paths,sort_keys=True).encode())[:18]!=ident:raise ValueError(('engine',ident))
                sources['engines'][ident]=paths
                for path,h in paths.items():
                    if h in digest:continue
                    member(out,'rules/'+h,(tree/path).read_bytes());digest[h]=True
            for tree in (root/'arcane-order-surge/engine',root/'arcane-order-surge/fixed-engine'):
                for p in sorted(tree.rglob('*')):
                    if not p.is_file() or p.suffix not in ('.mjs','.json'):continue
                    data=p.read_bytes();h=hashbytes(data);sources['study_rules'][p.relative_to(root).as_posix()]=h
                    if h not in digest:member(out,'rules/'+h,data);digest[h]=True
            member(out,'manifest.json',encode(sources))
        restored=consume(pending)
        os.replace(pending,archive)
        print(restored,'reconstituted source inputs and rule files;',archive.stat().st_size,'compressed bytes',flush=True)
    finally:
        pending.unlink(missing_ok=True)

def consume(archive,destination=None):
    verified=0
    def check(rel,body,expected):
        nonlocal verified
        if hashbytes(body)!=expected:raise ValueError(('stored input mismatch',rel))
        if destination:
            target=(destination/rel).resolve();target.relative_to(destination.resolve())
            if target.is_file():
                if hashbytes(target.read_bytes())!=expected:raise ValueError(('different existing input',target))
            else:
                target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(body)
        verified+=1
    with zipfile.ZipFile(archive) as z:
        spec=json.loads(z.read('manifest.json'))
        for group,h in spec['worlds'].items():
            check(group+'/world.json.gz',z.read('worlds/'+h),h)
        for group,h in spec.get('targets',{}).items():
            check(group+'/targets.json',z.read('targets/'+h),h)
        for lv in range(1,21):
            pool=z.read(f'level/{lv}/profiles.jsonl').splitlines()
            entries=json.loads(z.read(f'level/{lv}/groups.json'))
            for g,part in entries.items():
                if 'literal' in part:raw=z.read('literal/'+part['literal'])
                else:
                    doc=render(part['layout'],pool)
                    if hashbytes(doc)!=part['plain']:raise ValueError(('expanded character population',g,lv))
                    raw=bytes.fromhex(part['header'])+gzip.compress(doc,3,mtime=0)[10:]
                check(g+'/'+name(lv),raw,spec['levels'][str(lv)][g])
        for engine,paths in spec['engines'].items():
            manifest=json.dumps(paths,sort_keys=True).encode()
            if hashbytes(manifest)[:18]!=engine:raise ValueError(('restored engine version',engine))
            if destination:check('manifests/'+engine+'.json',manifest,hashbytes(manifest))
            for path,h in paths.items():check('engines/'+engine+'/'+path,z.read('rules/'+h),h)
        for path,h in spec.get('study_rules',{}).items():check(path,z.read('rules/'+h),h)
    return verified

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['freeze','verify','restore'])
    parser.add_argument('--root',type=Path,default=TMP);parser.add_argument('--archive',type=Path,default=ARCHIVE)
    parser.add_argument('--destination',type=Path);args=parser.parse_args()
    if args.action=='freeze':freeze(args.root,args.archive)
    elif args.action=='restore':
        if not args.destination:parser.error('Choose a destination for the recovered input files.')
        print(consume(args.archive,args.destination))
    else:print(consume(args.archive))
