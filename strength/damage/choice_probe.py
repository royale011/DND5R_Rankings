"""Measure first-eligible party decisions on a real complete high-tier physical lane."""
from contextlib import contextmanager
from copy import copy
from pathlib import Path
import hashlib
import json
import os
import struct
import time
from weakref import WeakKeyDictionary
from unittest.mock import patch
from .store import ROOT,digest

def candidates(cls,level):
    return cls in ("Cleric","Druid","Warlock") and level>=17

def approved(receipt):
    common=max(0.,receipt.get("combined_python_cpu",0.)-receipt.get("old_decision_cpu",0.)-receipt.get("fast_decision_cpu",0.))
    return receipt.get("completed_solver") and receipt["calls"]>=160 and receipt["old_decision_cpu"]>=.5 and (
        receipt["fast_decision_cpu"]<.84*receipt["old_decision_cpu"] and
        common+receipt["fast_decision_cpu"]<.92*(common+receipt["old_decision_cpu"]) and
        receipt["all_returned_values_equal"] and receipt["full_result_sha256"] and receipt["commitment"])

def combined(receipts):
    if any(approved(r) for r in receipts):return True
    if len(receipts)<2 or not all(r.get("completed_solver") and r["all_returned_values_equal"] and r["full_result_sha256"] and r["commitment"] for r in receipts):return False
    summary={**receipts[0],"calls":sum(r["calls"] for r in receipts)}
    for k in ("old_decision_cpu","fast_decision_cpu","combined_python_cpu"):summary[k]=sum(r[k] for r in receipts)
    return bool(approved(summary))

@contextmanager
def measured(output,who,card,lane):
    from remote_cohorts.stable_choices import indexed,source,GUARDS
    from dpr.resource_matrix.subclasses.party_model import PartyChoices
    cls,lv=card.cls,card.lv
    if not candidates(cls,lv) or os.name!="posix":
        yield None;return
    folder=ROOT/"tmp/strength-vectors/stage/damage-work/choice-capture";folder.mkdir(parents=True,exist_ok=True)
    primary=folder/f"{cls}-{lv}.json";secondary=folder/f"{cls}-{lv}-second.json"
    files=(primary,secondary);samples=[json.loads(p.read_bytes()) for p in files if p.is_file()]
    if combined(samples):
        with indexed(require_match=False):yield None
        return
    if len(samples)>=2 or any((x["identity"],x["career"],x["lane"])==(who,card.label,lane) for x in samples):
        yield None;return
    path=primary if not primary.is_file() else secondary
    # Only the representative AoE exchanges have enough real targets and
    # paid reactions to make an additional paired benchmark useful.
    if lane not in ("ranged_aoe","close_aoe"):
        yield None;return
    import fcntl
    fd=(folder/"capture.lock").open("a")
    try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:
        fd.close();yield None;return
    try:
        if path.exists():
            yield None;return
        original=PartyChoices.best
        with indexed(require_match=False) as valid:
            fast=PartyChoices.best
        if not valid or fast==original:
            yield None;return
        start=time.process_time();parts=[0.,0.];calls=0;states=WeakKeyDictionary();outcome=hashlib.sha256()
        certificate={}
        def compare(self,*args,**kwargs):
            nonlocal calls
            prior=states.get(self)
            if prior is None or prior[0] is not self.tables:
                shadow=copy(self);shadow.tables={};shadow.results={}
                states[self]=(self.tables,shadow)
            else:shadow=prior[1]
            # Alternate who incurs the cost of any shared pure price memo's
            # first calculation. Each decision implementation owns its independent
            # tables/cache, including shallow-copied counterfactual instances.
            pair=[None,None]
            for side in ((0,1) if calls%2==0 else (1,0)):
                t=time.process_time();answer=(fast if side else original)(shadow if side else self,*args,**kwargs)
                parts[side]+=time.process_time()-t;pair[side]=struct.pack(">dd",*answer)
            if pair[0]!=pair[1]:raise ValueError(("different complete paid support choice",who,lv,lane,calls))
            outcome.update(pair[0]);calls+=1
            return struct.unpack(">dd",pair[0])
        with patch.object(PartyChoices,"best",compare):yield certificate
        if "result" not in certificate or calls<160:return
        report={"class":cls,"level":lv,"identity":who,"career":card.label,"lane":lane,"calls":calls,"old_decision_cpu":parts[0],
                "fast_decision_cpu":parts[1],"combined_python_cpu":time.process_time()-start,"all_returned_values_equal":True,
                "ordered_totals_and_deployment_sha256":outcome.hexdigest(),"full_result_sha256":certificate["result"],"commitment":certificate["menu"],
                "completed_solver":True,"source_guards":GUARDS,"original_function":source(original)[1]}
        tmp=path.with_suffix(".new");tmp.write_text(json.dumps(report,ensure_ascii=False,indent=2),"utf8");os.replace(tmp,path)
    finally:fd.close()
