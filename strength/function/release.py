"""Hydrate or reconstruct a complete functional edition without modifying its frozen inputs."""
import json
import os
from pathlib import Path
import shutil
import tempfile
from .core import ROOT,sha
from strength.storage import current_release


def verified(folder):
    from .seal import EVIDENCE
    meta=folder/"function-manifest.json"
    if not meta.is_file():return None
    rec=json.loads(meta.read_bytes())
    if rec.get("edition")!="current":return None
    signed=folder/"function-current-verification.json"
    if not signed.is_file() or sha(signed)!=rec.get("current_verification"):raise ValueError(("functional current manifest changed",folder))
    for n,h in rec["files"].items():
        if Path(n).name!=n or not n.startswith("function") or not n.endswith(".sqlite3"):
            raise ValueError(("unexpected published functional asset",n))
        if not (folder/n).is_file() or sha(folder/n)!=h:raise ValueError(("functional numerical hash mismatch",n))
    for n,h in rec.get("evidence_files",{}).items():
        if n not in EVIDENCE or sha(folder/n)!=h:raise ValueError(("functional evidence changed",n))
    return rec


def build(output,*,source_root=None,edition="current"):
    from .build import build as former
    output=Path(output).resolve()
    if edition=="historical":return former(output,source_root=source_root)
    if edition!="current":raise ValueError(("unknown functional edition",edition))
    sources=[]
    if source_root:sources.append(Path(source_root).resolve())
    if (ROOT/"data/strength/current.json").is_file():sources.append(current_release().resolve())
    sources.append((ROOT/"tmp/strength-vectors/stage").resolve())
    for source in dict.fromkeys((output,*sources)):
        rec=verified(source) if source.is_dir() else None
        if not rec:continue
        if source==output:return rec
        output.mkdir(parents=True,exist_ok=True)
        dense=sorted(rec["files"])
        from .seal import EVIDENCE
        extra=list(rec.get("evidence_files") or [n for n in EVIDENCE if (source/n).is_file()])
        with tempfile.TemporaryDirectory(dir=output,prefix=".function-hydrate-") as td:
            for n in (*dense,*extra,"function-manifest.json"):
                origin=source/n;target=output/n
                if target.exists() and sha(origin)==sha(target):continue
                tmp=Path(td)/n;shutil.copyfile(origin,tmp)
                if n in rec["files"] and sha(tmp)!=rec["files"][n]:raise ValueError(("function transfer",n))
                os.replace(tmp,target)
        return verified(output)
    # From raw observations, the input directory for each other domain belongs
    # to that domain; this rebuild only emits its own numerical shards.
    former(output,source_root=source_root)
    from .upgrade import metadata
    from .current_publish import publish
    from .current_gates import compute
    from .finalize import run
    from .causal import build as causal
    from .compact_causal import pack,facts
    from .seal import seal
    metadata(output);causal(output);pack(output);facts(output)
    publish(output,arcana=True,printed=True);compute(output);run(output)
    return seal(output)
