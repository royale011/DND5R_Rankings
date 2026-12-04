"""Build and atomically install a private closure with verified target bytes."""
import base64,gzip,hashlib,json,os,re,subprocess,sys
from pathlib import Path
try:from .flow_host import CACHE,HERE,ROOT,WORK,remote,sha,state
except ImportError:from flow_host import CACHE,HERE,ROOT,WORK,remote,sha,state
PARENT=HERE.parent
BOOTSTRAP=r"""
import base64,gzip,hashlib,json,os,pathlib,re,shutil,sys,tempfile
from pathlib import Path
packet=json.loads(gzip.decompress(sys.stdin.buffer.read()))
manifest=base64.b64decode(packet['manifest'],validate=True);tag=hashlib.sha256(manifest).hexdigest()
assert tag==sys.argv[1] and re.fullmatch('[a-f0-9]{64}',tag)
root=Path.home()/'.cache/dnd5r-remote-dice';root.mkdir(exist_ok=True,mode=0o700)
dest=root/tag;metadata=json.loads(manifest);pools=metadata['files']
assert set(packet['files'])==set(pools) and len(pools)<=24 and all(re.fullmatch(r'((remote_service|cpu_lease)\.py|[a-f0-9]{24}/(simulate|orb|martial|dunamancy)\.mjs)',n) for n in pools)
def verify(folder):
    for name,check in pools.items():
        src=folder/name
        if src.is_symlink() or hashlib.sha256(src.read_bytes()).hexdigest()!=check:raise ValueError('unexpected installed file '+name)
    if (folder/'manifest.json').read_bytes()!=manifest:raise ValueError('manifest bytes differ')
if not dest.exists():
    tmp=Path(tempfile.mkdtemp(dir=root,prefix='incoming-'))
    try:
        for name,code in packet['files'].items():
            target=tmp/name;target.parent.mkdir(exist_ok=True);target.write_bytes(base64.b64decode(code,validate=True))
        (tmp/'manifest.json').write_bytes(manifest);verify(tmp)
        try:tmp.rename(dest)
        except OSError:
            if not dest.is_dir():raise
    finally:
        if tmp.exists():shutil.rmtree(tmp)
if dest.is_symlink():raise ValueError('unexpected directory link')
verify(dest);print(json.dumps({'tag':tag,'count':len(pools),'bytes':sum((dest/n).stat().st_size for n in pools)}))
"""
def package():
    sys.path.insert(0,str(PARENT))
    from official_damage_barbs_kernel import program
    from official_damage_barbs_extension import combined
    from official_damage_barbs_kernel_fast import selected
    matrix=ROOT/'dpr/resource_matrix';files={n:(HERE/n).read_bytes() for n in ('remote_service.py','cpu_lease.py')};kernels={};entries={};versions={}
    for label,provider in (('official',program),('expanded',combined)):
        path,physics=provider()
        local=Path(path);fast=Path(selected(local,physics))
        for variant in dict.fromkeys((local,fast)):
            source=variant.read_bytes();declared=(matrix/'subclasses/orb.mjs').resolve().as_uri().encode()
            if source.count(declared)!=1:raise ValueError('unrecognized Orb import '+str(variant))
            wire=source.replace(declared,b'./orb.mjs')
            imports=set(re.findall(rb'from\s*["\x27]([^"\x27]+)["\x27]',wire))
            if imports!={b'node:fs',b'node:readline',b'./martial.mjs',b'./orb.mjs',b'./dunamancy.mjs'}:raise ValueError(('unregistered kernel dependency',imports))
            deps={'simulate.mjs':wire,'orb.mjs':(matrix/'subclasses/orb.mjs').read_bytes(),
                  'martial.mjs':(variant.parent/'martial.mjs').read_bytes(),'dunamancy.mjs':(variant.parent/'dunamancy.mjs').read_bytes()}
            if any(re.search(rb'\b(?:import|from)\s*["\x27]',v) for k,v in deps.items() if k!='simulate.mjs'):raise ValueError('unregistered transitive import')
            ident=sha(b'\0'.join(deps[v] for v in sorted(deps)))[:24]
            for name,data in deps.items():files[ident+'/'+name]=data
            kernels[ident]=ident+'/simulate.mjs'
            guard=re.findall(rb'if\(\(e\.kind==="save" \|\| e\.kind==="auto"\)((?: && (?:!e\.\w+|e\.\w+===undefined))*)\)return exact\(job,e,1\);',source)
            if len(guard)!=1 or b'if(!plan.length)return job.actorReport?[0,0,0,0,0,0]:[0,0,0,0];' not in source:
                raise ValueError('unrecognized result-width rules '+str(variant))
            forbid=re.findall(r'!e\.(\w+)',guard[0].decode());absent=re.findall(r'e\.(\w+)===undefined',guard[0].decode())
            entries[str(variant.resolve())]=dict(key=ident,original=sha(source),wire=sha(wire),physical=physics,label=label,
                exactBlocked=forbid,exactAbsent=absent)
            if variant==fast:versions[label]=str(variant.resolve())
        versions[label+'/original']=str(local.resolve())
    manifest=dict(version=1,node=subprocess.check_output(['node','--version']).decode().strip(),files={n:sha(b) for n,b in files.items()},kernels=kernels)
    encoded=json.dumps(manifest,sort_keys=True,separators=(',',':')).encode()
    packet={'manifest':base64.b64encode(encoded).decode(),'files':{n:base64.b64encode(b).decode() for n,b in files.items()}}
    compressed=gzip.compress(json.dumps(packet,separators=(',',':')).encode(),mtime=0);tag=sha(encoded)
    result=json.loads(remote(['python3','-c',BOOTSTRAP,tag],compressed,timeout=30).stdout)
    if result['tag']!=tag or result['count']!=len(files):raise ValueError('incomplete verified remote closure')
    config=dict(tag=tag,remote=CACHE+'/'+tag,node=manifest['node'],entries=entries,versions=versions,bytes=result['bytes'],wireBytes=len(compressed),hashes=manifest['files'])
    state('bundle.json',config);return config
if __name__=='__main__':
    config=package();print(config['tag'],len(config['entries']),config['bytes'],config['wireBytes'])
