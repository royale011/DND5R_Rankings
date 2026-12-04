"""Pin each new physical worker to one complete generation of the vector source."""
from contextlib import contextmanager
from pathlib import Path
import hashlib
import importlib
import importlib.util
import json
import os
import sys
import tempfile
from .store import ROOT,digest

ACTIVE=None
PINNED_TRANSACTION=0
KEEP={"store","source_snapshot","queue","pc_worker","pc_assist","postflight","flowservice","__main__"}

@contextmanager
def installing_guard():
    if os.name!="posix":
        yield;return
    import fcntl
    f=ROOT/"tmp/strength-vectors/.damage-source-install.lock";f.parent.mkdir(parents=True,exist_ok=True)
    with f.open("a+b") as fd:
        fcntl.flock(fd,fcntl.LOCK_SH)
        try:yield
        finally:fcntl.flock(fd,fcntl.LOCK_UN)

def sources():
    base=ROOT/"strength/damage"
    for _ in range(3):
        with installing_guard():
            files=sorted((*base.glob("*.py"),*base.glob("*.json")))
            before={p.name:(p.stat().st_mtime_ns,p.stat().st_size) for p in files}
            body={p.name:p.read_bytes() for p in files}
            after={p.name:(p.stat().st_mtime_ns,p.stat().st_size) for p in files}
        if before==after:return body
    raise RuntimeError("damage source changed during all three attempts to capture one generation")

def immutable(path,payload):
    if path.is_file():
        if path.read_bytes()!=payload:raise ValueError(("immutable file no longer matches its content address",path))
        return
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as fp:
        fp.write(payload);name=Path(fp.name)
    try:
        # Use create-only links for this independent self-owned staging file,
        # never a hardlink to an editable working tree or numerical parent.
        try:os.link(name,path)
        except FileExistsError:
            if path.read_bytes()!=payload:raise ValueError(("concurrent source publishers differ",path))
    finally:name.unlink(missing_ok=True)

def stage():
    bundle=sources();checks={n:hashlib.sha256(data).hexdigest() for n,data in bundle.items()};sha=digest(checks)
    folder=ROOT/"tmp/strength-vectors/damage-code"/sha
    marker=folder/"snapshot-ready.json";folder.mkdir(parents=True,exist_ok=True)
    if marker.is_file():
        if json.loads(marker.read_bytes())!=checks:raise ValueError(("wrong pinned source receipt",sha))
    else:
        for name,blob in bundle.items():immutable(folder/name,blob)
        immutable(marker,json.dumps(checks,sort_keys=True,separators=(",",":")).encode())
    return sha

def activate(sha):
    if len(sha)!=64 or any(c not in "0123456789abcdef" for c in sha):raise ValueError("invalid source bundle")
    root=ROOT/"tmp/strength-vectors/damage-code";f=root/sha/"snapshot-ready.json"
    if not f.is_file() or digest(json.loads(f.read_bytes()))!=sha:raise ValueError(("incomplete source bundle",sha))
    pointer=root/"active.json"
    with tempfile.NamedTemporaryFile(dir=root,mode="w",encoding="utf8",delete=False) as tmp:
        json.dump({"source_bundle":sha},tmp);p=Path(tmp.name)
    os.replace(p,pointer)

def pin():
    global ACTIVE
    if PINNED_TRANSACTION and ACTIVE:return ACTIVE
    root=ROOT/"tmp/strength-vectors/damage-code";pointer=root/"active.json"
    if not pointer.is_file():activate(stage())
    sha=os.environ.get("DND5R_TEST_STAGED_SOURCE") or json.loads(pointer.read_bytes())["source_bundle"]
    if len(sha)!=64 or any(x not in "0123456789abcdef" for x in sha):raise ValueError("bad source bundle selector")
    if ACTIVE==sha:return sha
    folder=root/sha;manifest=json.loads((folder/"snapshot-ready.json").read_bytes())
    if digest(manifest)!=sha:raise ValueError(("incorrect numerical worker source manifest",sha))
    # Verify all inputs once at process adoption. Repeated cohorts/retries
    # inspect only the atomically published 64-character generation pointer.
    for key,wanted in manifest.items():
        if hashlib.sha256((folder/key).read_bytes()).hexdigest()!=wanted:raise ValueError(("damaged frozen worker source",sha,key))
    package=sys.modules[__package__];prefix=package.__name__+"."
    # The package __init__ and CLI may have imported some public APIs before
    # the lease was acquired. Reload those *before* any paid job starts; the
    # immutable project ROOT from store still points at the resource checkout.
    for key,value in list(sys.modules.items()):
        if not key.startswith(prefix) or key[len(prefix):] in KEEP:continue
        del sys.modules[key];leaf=key[len(prefix):]
        if getattr(package,leaf,None) is value:delattr(package,leaf)
    package.__path__=[str(folder)]
    if package.__spec__ is not None:package.__spec__.submodule_search_locations=package.__path__
    importlib.invalidate_caches()
    entry=folder/"__init__.py"
    exec(compile(entry.read_bytes(),str(entry),"exec"),package.__dict__)
    ACTIVE=sha;os.environ["DND5R_DAMAGE_SOURCE_BUNDLE"]=sha
    return sha

def entry(module,preferred,fallback,*args,**kwargs):
    """Dispatch the runner itself, as well as its imports, from the same sealed bundle."""
    global PINNED_TRANSACTION
    sha=pin();folder=ROOT/"tmp/strength-vectors/damage-code"/sha
    receipt=folder/"worker-smoke.json"
    smoke_result=json.loads(receipt.read_bytes()) if receipt.is_file() else smoke()
    if smoke_result.get("source_bundle")!=sha or not smoke_result.get("worker_entries_loaded"):raise ImportError(("worker source not admitted",sha))
    path=folder/(module+".py");key=__package__+"._pinned_entry_"+module+"_"+sha
    if key not in sys.modules:
        spec=importlib.util.spec_from_file_location(key,path);obj=importlib.util.module_from_spec(spec)
        sys.modules[key]=obj;spec.loader.exec_module(obj)
    obj=sys.modules[key];fn=getattr(obj,preferred,None) or getattr(obj,fallback)
    PINNED_TRANSACTION+=1
    try:return fn(*args,**kwargs)
    finally:PINNED_TRANSACTION-=1

def smoke():
    """Fail before admitting work if an internal import is not in this generation."""
    import ast
    sha=pin();p=ROOT/"tmp/strength-vectors/damage-code"/sha
    expected=json.loads((p/"snapshot-ready.json").read_bytes());visited=set()
    fields={f[:-3] for f in expected if f.endswith(".py")}
    imports=set()
    for name in sorted(fields-{"__main__"}):
        src=ast.parse((p/(name+".py")).read_bytes())
        for item in ast.walk(src):
            if not isinstance(item,ast.ImportFrom) or item.level!=1:continue
            if item.module:
                dependency=item.module.split(".",1)[0]
                if dependency not in fields:raise ImportError((name,"missing frozen dependency",dependency))
                visited.add(dependency)
                if "." not in item.module:
                    imports.update((dependency,a.name) for a in item.names if a.name!="*")
            else:
                for a in item.names:
                    if a.name not in fields and not hasattr(sys.modules[__package__],a.name):raise ImportError((name,a.name))
    for mod,member in sorted(imports):
        origin=importlib.import_module(__package__+"."+mod)
        if not hasattr(origin,member):raise ImportError(("missing frozen API",mod,member,sha))
    # Import the exact call targets used before a worker reaches its own
    # try/finally. A missing optional speedup uses its existing default path.
    for name,attrs in (("yield_seat",("due","ElasticYield","pc_due","PCLoanCheckpoint")),
                       ("priority",("consume",)),("replay",("run_taskset",)),("source_revision",("needed",)),
                       ("printed_choices",("selected_sheet",)),("alias_checks",("approved_current",))):
        m=importlib.import_module(__package__+"."+name)
        for a in attrs:
            if not hasattr(m,a):raise ImportError((name,a,sha))
    result={"source_bundle":sha,"internal_modules":len(fields),"statically_checked_dependencies":len(visited),
            "verified_internal_call_targets":len(imports),"worker_entries_loaded":True}
    out=p/"worker-smoke.json";immutable(out,json.dumps(result,sort_keys=True,separators=(",",":")).encode())
    return result
