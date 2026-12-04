"""Process-local source provenance, including the empty-checkout regression."""
from pathlib import Path
import hashlib,os,sys

def watch(root,output,declared=()):
    root=Path(root).resolve();output=Path(output).resolve();allowed={Path(p).resolve() for p in declared}
    protected=tuple((root/x).resolve() for x in ('tmp','data/strength','homebrews'))
    unavailable={'official-review-checklist.md','identities.csv','book-pairs.csv'}
    class Tracked(set):active=True
    inputs=Tracked();rejected=[]
    def observe(event,args):
        if not inputs.active or event not in ('open','sqlite3.connect') or not args or not isinstance(args[0],(str,bytes)):return
        name=os.fsdecode(args[0])
        if name==':memory:':return
        if name.startswith('file:'):
            from urllib.parse import urlsplit
            from urllib.request import url2pathname
            name=url2pathname(urlsplit(name).path)
        path=Path(name).absolute()
        if path.is_relative_to(output):return
        if path not in allowed and (path.name in unavailable or any(path.is_relative_to(f) for f in protected)):
            rejected.append(path.as_posix());raise RuntimeError(('forbidden old roster, numeric release, private or scratch input',path))
        if path.is_relative_to(root) and path.suffix not in ('.pyc','.pyd') and '.git' not in path.parts and path.is_file():inputs.add(path)
    sys.addaudithook(observe)
    return inputs,rejected

def modules(root,inputs):
    for m in list(sys.modules.values()):
        f=getattr(m,'__file__',None)
        if f:
            p=Path(f).resolve()
            if p.is_relative_to(root) and p.suffix=='.py' and p.is_file():inputs.add(p)

def hash_files(root,inputs):
    return {p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(inputs) if p.is_relative_to(root)}
