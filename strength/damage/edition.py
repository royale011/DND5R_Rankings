"""Evidence for replaying a published physical menu across the 5etools patch."""
from __future__ import annotations
from functools import cache
import gzip
import hashlib
import json
import sqlite3
import subprocess
import zlib
from pathlib import Path
from .store import ROOT,HERE,STAGE,file_sha,digest,legacy_imports

PREVIOUS=ROOT/"tmp/resource-refresh-20261202/english-v2.41.3-frozen"
CURRENT=ROOT/"5etools-src"
RULES={"official":"edb07ab029b00cdc63fc76d34c0ab40826873e846d1f661ee35c573a95fa5d64",
       "expanded":"d05b6cab3ecb1856898c39265c1877c217a69b631168a8bbc92b9e98b61261ee"}
NEW_HEAD="59e39dfbedd660ddaa044eed05972fe52c1b1f0c"

@cache
def patch_proof():
    actual=subprocess.check_output(["git","-C",str(CURRENT),"rev-parse","HEAD"],text=True).strip()
    if actual!=NEW_HEAD:raise ValueError(("this damage bridge is for the checked patch",actual))
    old=PREVIOUS/"data";new=CURRENT/"data";opponents="bestiary/bestiary-xmm.json"
    if old.exists():
        old_xmm=file_sha(old/opponents)
    else:
        old_xmm=hashlib.sha256(subprocess.check_output(["git","-C",str(CURRENT),"show","v2.41.3:data/"+opponents])).hexdigest()
    if old_xmm!=file_sha(new/opponents):raise ValueError("published encounter target population changed")
    legacy_imports()
    from official_damage_barbs_extension import revision as ext_revision,combined
    from official_damage_barbs_full import revision as official_revision
    from official_damage_barbs_kernel import program
    from dpr.resource_matrix import engine
    from official_dpr_party_policies import policy
    from .imports import OFFICIAL_DICE,EXPANDED_DICE
    from .portable import program as portable_program
    import inspect
    import official_damage_barbs_extension as extension
    native=portable_program("official");expanded=portable_program("expanded")
    expanded_rule=digest([extension.code_stamp(),expanded[1],
         hashlib.sha256(inspect.getsource(extension.scc.annotate).encode()).hexdigest(),
         hashlib.sha256(Path(extension.__file__).read_bytes()).hexdigest()])
    actual_rules={"official":official_revision(),"expanded":expanded_rule}
    if actual_rules!=RULES:raise ValueError(("unmatched original decision closure",actual_rules))
    if (native[1],expanded[1])!=(OFFICIAL_DICE,EXPANDED_DICE):raise ValueError("physical RNG changed")
    if policy()!="3501b8e1a37257d7f6c22fc0db05808ba56b9e324bdef8650bdb0e20a727890d":raise ValueError("party policy changed")
    changes=subprocess.check_output(["git","-C",str(CURRENT),"diff","--name-only","v2.41.3","v2.41.4","--","data"],text=True).splitlines()
    return dict(current=actual,previous="v2.41.3",targets_sha256=old_xmm,rules=actual_rules,
                funding_policy=policy(),dice={"official":OFFICIAL_DICE,"expanded":EXPANDED_DICE},
                updated_data_files=changes,base_target="XMM",external_input="same registered engine and printed physical itinerary; exact per-card menu and formation match required")


def signed_key(card,lane,revision=None):
    if card.source not in ("official","expanded"):return None
    from dpr.resource_matrix.subclasses.measure import lane_keys
    from dpr.resource_matrix.subclasses.deployment import preparation
    from extension_damage_engine import scopes
    origin=card.source
    from .arcana_sources import magen_cost
    with magen_cost(getattr(card.spec,"key",""),card.lv):
        base=preparation(card.cls,card.lv,card.spec,card.choices["career"]) if origin=="official" else scopes(card.sheet)
    if not hasattr(card,"_old_sigs"):
        card._old_sigs=lane_keys(card.ports,base)
    signal=repr(card._old_sigs[lane])
    if origin=="official":
        args=[revision or RULES[origin],patch_proof()["dice"][origin],card.cls,card.lv,signal,"external",card.selected,card.fee]
    else:args=[revision or RULES[origin],card.cls,card.lv,signal,"generic ally / staff",bool(card.sheet.pool)]
    return digest(args)


from functools import lru_cache

@lru_cache(maxsize=2)
def envelope(path,stamp):
    if not path.is_file():return None
    with gzip.open(path,"rt",encoding="utf8") as stream:return json.load(stream)

def retrieve(card,lane,identity=None):
    legacy_imports()
    signal=signed_key(card,lane)
    if signal is None:return None
    from official_dpr_party_policies import observed
    kind=card.source;cls=card.cls;lv=card.lv
    from official_damage_barbs_inputs import SCRATCH
    if kind=="official" and identity:
        source_key="EldritchKnight" if identity.startswith("Fighter/Eldritch Knight/") else identity
        envelope_path=SCRATCH/("full-"+RULES[kind][:16])/(digest(source_key)[:18]+f"-{lv}.json.gz")
        doc=envelope(envelope_path,envelope_path.stat().st_mtime_ns) if envelope_path.is_file() else None
        if doc and doc.get("previousRules") and doc.get("sameNamedReactions"):
            from official_damage_barbs_reserved import applicable
            prior=signed_key(card,lane,doc["previousRules"])
            printed=next((h for opt,on,w,part,l,h in doc["records"] if opt==card.choices["career"] and on==card.selected and l==lane),None)
            if not applicable(source_key,lv) and prior==printed:signal=prior
    elif kind=="expanded" and identity:
        envelope_path=SCRATCH/("extension-full-"+RULES[kind][:16])/(digest(identity)[:18]+f"-{lv}.json.gz")
        doc=envelope(envelope_path,envelope_path.stat().st_mtime_ns) if envelope_path.is_file() else None
    else:doc=None
    prove=observed(kind,cls,lv,[signal]).get(signal)
    if prove is None:return None
    prefix="full-" if kind=="official" else "extension-full-"
    stem=cls if kind=="official" else hashlib.sha256(cls.encode()).hexdigest()[:12]
    path=SCRATCH/(prefix+RULES[kind][:16])/(stem+f"-{lv}.sqlite3")
    if doc and signal in doc["values"]:
        raw=prove[2] or doc["values"][signal]
        return raw,{"raw_key":signal,"retained_count":prove[0],"ordered_set_proof":prove[1],"amended":prove[2] is not None,"envelope":str(envelope_path.relative_to(ROOT)),"previous_rules":doc.get("previousRules"),"patch_audit":digest(patch_proof()),"physics":patch_proof()["dice"][kind]}
    if not path.is_file():return None
    db=sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)
    try:row=db.execute("SELECT v FROM measured WHERE k=?",(signal,)).fetchone()
    finally:db.close()
    if row is None:return None
    raw=prove[2] or json.loads(zlib.decompress(row[0]))
    record={"raw_key":signal,"retained_count":prove[0],"ordered_set_proof":prove[1],"amended":prove[2] is not None,
            "source":path.relative_to(ROOT).as_posix(),"source_version":patch_proof()["current"],
            "patch_audit":digest(patch_proof()),"physics":patch_proof()["dice"][kind]}
    return raw,record
