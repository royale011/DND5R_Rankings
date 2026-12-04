"""Treat location-only orb imports as the same signed program on Windows and FLOW."""
from functools import cache
import hashlib
from pathlib import Path
import re
import json
import os
import tempfile
from .store import ROOT,legacy_imports

CANONICAL_ORB="file:///C:/Users/royal/Documents/DND/5R/dpr/resource_matrix/subclasses/orb.mjs"

@cache
def program(kind):
    legacy_imports()
    from official_damage_barbs_kernel import program as official
    from official_damage_barbs_extension import combined as expanded
    from .imports import OFFICIAL_DICE,EXPANDED_DICE
    if kind not in ("official","expanded","published-branch","named"):raise ValueError(kind)
    make=official if kind=="official" else expanded
    expected=OFFICIAL_DICE if kind=="official" else EXPANDED_DICE
    script,actual=make()
    other=[(script.parent/f).read_text("utf8") for f in ("martial.mjs","dunamancy.mjs")]
    raw=script.read_text("utf8")
    if hashlib.sha256("\0".join((raw,*other)).encode()).hexdigest()!=actual:raise ValueError("changed native three-file closure")
    # The generator's one absolute import is the previously fingerprinted
    # resource_matrix/subclasses/orb.mjs. A location cannot change its implementation.
    orb=(ROOT/"dpr/resource_matrix/subclasses/orb.mjs").resolve()
    names=re.findall(r'from "(file://[^"]+)"',raw)
    if names!=[orb.as_uri()]:raise ValueError(("unknown local import; inspect before reusing dice",names))
    port=raw.replace('from "'+orb.as_uri()+'"','from "'+CANONICAL_ORB+'"')
    if hashlib.sha256("\0".join((port,*other)).encode()).hexdigest()!=expected:raise ValueError(("physics differ beyond the orb import path",kind,actual))
    return script,expected,actual

@cache
def fast_candidate(kind):
    """Apply the certified Windows transform after normalizing exactly one import."""
    from .store import legacy_imports
    legacy_imports()
    from official_damage_barbs_kernel_fast import selected,variant
    original,canonical,native=program(kind)
    if native==canonical:return selected(original,canonical)
    local=(ROOT/"dpr/resource_matrix/subclasses/orb.mjs").resolve().as_uri()
    raw=original.read_text("utf8")
    if raw.count('from "'+local+'"')!=1:raise ValueError("expected one verified local orb import")
    # The canonical copy is inspected by the pre-existing source/payoff verifier,
    # never executed on this host, where that Windows import would be invalid.
    with tempfile.TemporaryDirectory(prefix="dpr-save-selector-") as d:
        place=Path(d);f=place/original.name
        for name in ("martial.mjs","dunamancy.mjs"):
            (place/name).write_bytes((original.parent/name).read_bytes())
        f.write_text(raw.replace('from "'+local+'"','from "'+CANONICAL_ORB+'"'),encoding="utf8",newline="\n")
        fast=selected(f,canonical)
        if fast==f:
            # A restored release need not retain the old temporary benchmark
            # CSVs. Verify the actual transformed text against the published
            # full canonical digest and the local complete real-batch receipt.
            archived=Path(__file__).with_name("flow-save-cache-controls.json")
            if archived.is_file():
                info=json.loads(archived.read_text("utf8"))["kernels"].get(canonical,{})
                candidate=variant(f,canonical)
                if info.get("admitted") and hashlib.sha256(candidate.read_text("utf8").encode()).hexdigest()==info.get("canonical_fast_sha256"):
                    fast=candidate
        if fast==f:return original
        text=fast.read_text("utf8")
    if text.count('from "'+CANONICAL_ORB+'"')!=1:raise ValueError("uncertified optimized import closure")
    normalized_sha=hashlib.sha256(text.encode()).hexdigest()
    adapted=text.replace('from "'+CANONICAL_ORB+'"','from "'+local+'"')
    name=original.with_name("simulate-portable-save-"+normalized_sha[:20]+".mjs")
    if name.is_file():
        if name.read_text("utf8")!=adapted:raise ValueError(("cached fast sampler differs",name))
    else:
        with tempfile.NamedTemporaryFile(mode="w",encoding="utf8",newline="\n",dir=name.parent,delete=False) as tmp:
            tmp.write(adapted);path=Path(tmp.name)
        os.replace(path,name)
    if name.read_text("utf8").replace('from "'+local+'"','from "'+CANONICAL_ORB+'"')!=text:
        raise ValueError("portable fast source differs outside the certified location")
    return name

def selected_flow(kind):
    original,canonical,native=program(kind)
    control=Path(__file__).with_name("flow-save-cache-controls.json")
    if not control.is_file():
        control=ROOT/"tmp/strength-vectors/stage/damage-flow-save-cache-controls.json"
    if not control.is_file():return original
    tested=json.loads(control.read_text("utf8"))["kernels"].get(canonical)
    if not tested or not tested.get("admitted") or tested["native"]!=native:return original
    checks=tested.get("cases",())
    if {r["fixture"] for r in checks}!={"purchased-save-256","purchased-save-8192","mixed","weapon-state-control"}:return original
    if any(len(r.get("ordered_result_sha256",""))!=64 or len(r.get("original",()))<4 or len(r.get("cached",()))<4 for r in checks):return original
    fast=fast_candidate(kind)
    actual=hashlib.sha256(fast.read_bytes()).hexdigest()
    if actual!=tested["local_fast_sha256"]:return original
    return fast
