"""Provenance for executable files in a standalone DPR checkout."""
from __future__ import annotations
from pathlib import Path
from functools import cache
import atexit
import json
import os
import sys

from .store import ROOT,file_sha


def observe(directory):
    """Record imported source modules and numeric/data programs read as text. No timing hook."""
    if not directory:return
    root=ROOT.resolve();dest=Path(directory).resolve();dest.mkdir(parents=True,exist_ok=True);js=set()
    def log(event,args):
        if event!="open" or not args or not isinstance(args[0],(str,bytes)):return
        name=os.fsdecode(args[0])
        if not name.endswith((".mjs",".inc",".c",".cpp",".cl")):return
        p=Path(name).absolute()
        if p.is_relative_to(root):
            rel=p.relative_to(root)
            if rel.parts[0] in ("dpr","docs","strength","tools"):js.add(rel.as_posix())
    sys.addaudithook(log)
    def finish():
        loaded=set()
        for mod in list(sys.modules.values()):
            path=getattr(mod,"__file__",None)
            if not path:continue
            p=Path(path).absolute()
            if p.suffix!=".py" or not p.is_relative_to(root):continue
            rel=p.relative_to(root)
            if rel.parts[0] in ("dpr","docs","strength","tools"):loaded.add(rel.as_posix())
        (dest/f"worker-{os.getpid()}.json").write_text(json.dumps({"python_imports":sorted(loaded),
                   "numeric_or_read_as_source":sorted(js)},sort_keys=True,ensure_ascii=False,indent=1),"utf8")
    atexit.register(finish)


def programs(root=ROOT):
    """The portable source list is data, reviewable independently of a developer's checkout."""
    root=Path(root);manifest=root/"strength/damage/rebuild-programs.json"
    return json.loads(manifest.read_bytes())
