"""Compare the complete original party outputs, purchases, deployments and stable ties."""
from __future__ import annotations
import argparse
from collections import defaultdict
from copy import copy
import gzip
import hashlib
import json
import math
from pathlib import Path
import random
from types import SimpleNamespace

from broker import canon,digest
from dpr.resource_matrix.model import Access
from dpr.resource_matrix.scoring import fits
from dpr.resource_matrix.subclasses.deployment import allowed
from dpr.resource_matrix.subclasses.party_model import PartyChoices
from reference import original_card
from production import dump
from stable_choices import GUARDS,indexed,lookup

HERE=Path(__file__).resolve().parent


def truth(table,state,scope):
    return max((value for (req,tag),value in table.items() if fits(req,state) and allowed(tag,scope)),
               key=lambda value:value[0],default=(0.,0.))


def boundaries():
    low=Access()
    ally=Access(allies=1)
    paid=Access(spend=1,allies=1)
    full=frozenset(("sccFirstAlly","simulacrum"))
    fixed={(low,"sccFirstAlly"):(12.,3.),(low,"simulacrum"):(12.,9.),(paid,"sccFirstAlly+simulacrum"):(20.,4.)}
    owner=SimpleNamespace(tables={"m":fixed})
    assert lookup(owner,"m",ally,full,fits,allowed)==(12.,3.)
    assert lookup(owner,"m",ally,frozenset(("simulacrum",)),fits,allowed)==(12.,9.)
    assert lookup(owner,"m",paid,full,fits,allowed)==(20.,4.)
    assert lookup(owner,"m",paid,frozenset(),fits,allowed)==(0.,0.)
    shadow=copy(owner)
    shadow.tables={"m":dict(reversed(fixed.items()))}
    assert lookup(shadow,"m",ally,full,fits,allowed)==(12.,9.)
    assert lookup(owner,"m",ally,full,fits,allowed)==(12.,3.)
    # In the live method a tie with the independent paid baseline retains that
    # baseline, including its unit attribution. Check that original instruction.
    import inspect
    assert "return result if result[0]>baseline[0] else baseline" in inspect.getsource(PartyChoices.best)
    rng=random.Random(641208)
    tags=("","a","b","c","a+b","a+c","b+c","a+b+c")
    states=[Access(*[rng.randrange(3) for _ in range(5)]) for _ in range(36)]
    scopes=[frozenset(v for j,v in enumerate("abc") if i&(1<<j)) for i in range(8)]
    count=0
    for nr in range(55):
        vals={}
        for i in range(120):
            key=(rng.choice(states),rng.choice(tags))
            score=float(rng.randrange(5)-2)
            if nr%7==0 and i%21==0:score=(math.nan,math.inf,-math.inf)[i%3]
            vals[key]=(score,float(i))
        owner=SimpleNamespace(tables={"a":vals})
        for scope in scopes:
            for state in states:
                old=truth(vals,state,scope)
                result=lookup(owner,"a",state,scope,fits,allowed)
                assert result is old or result==old
                count+=1
        shadow=copy(owner)
        shadow.tables={"a":{}}
        assert lookup(shadow,"a",states[-1],scopes[-1],fits,allowed)==(0.,0.)
    original=PartyChoices.best
    def unknown(*args):return (float("nan"),0)
    PartyChoices.best=unknown
    try:
        with indexed() as active:assert not active and PartyChoices.best is unknown
    finally:
        PartyChoices.best=original
    return count,dict(stable_tie=True,scope_filter=True,payment_and_baseline=True,separate_shadow=True,
                      nonfinite_original=True,unrecognized_source_keeps_original=True)


def run_one(folder,measure_missing=False):
    card=json.loads(gzip.decompress((folder/"input.json.gz").read_bytes()))
    ref=folder/"receipt.json"
    cold=folder/"verified-dice.sqlite3"
    paid_cache=cold if cold.is_file() else None
    if ref.is_file():
        meta=json.loads(ref.read_bytes());original=meta.get("reference",{});oracle=meta["remote"]["answer"]
        if measure_missing and not original.get("cpu"):
            original,original_data=original_card(card,paid_cache)
            if original["sha256"]!=oracle:raise ValueError("fresh original differs from published control")
    elif (folder/"direct.json").is_file():
        prior=json.loads((folder/"direct.json").read_bytes())
        original,original_data=original_card(card,paid_cache)
        if digest(canon(original_data["value"]))!=prior["base"] or card["hash"]!=prior["h"]:
            raise ValueError("the original complete baseline does not reproduce its signed source")
        oracle=original["sha256"]
    else:
        original={};oracle=digest(canon(json.loads(gzip.decompress((folder/"expected.json.gz").read_bytes()))))
    with indexed(require_match=True):new,value=original_card(card,paid_cache)
    if new["sha256"]!=oracle:raise ValueError(("indexed computation changed the signed full card",card["hash"]))
    return {"h":card["hash"],"cls":card["cls"],"who":card["who"],"lv":card["lv"],"lane":card["lane"],
            "fixed":card["option"],"paid":card["own"],"fee":card["fee"],"reference":oracle,"actual":new["sha256"],
            "retained":len(value["retained"]),"ordered_witness_sha":digest(canon(value["retained"])),
            "party_changed":value["amended"] is not None,"old_cpu":original.get("cpu"),"indexed_cpu":new["cpu"],
            "original_wall":original.get("wall"),"indexed_wall":new["wall"],"price_coverage":card["dice"]}


def receipt_parts(paths,folder,measure_missing=False):
    folder.mkdir(parents=True,exist_ok=True)
    for value in paths:
        p=Path(value)
        row=run_one(p,measure_missing)
        row["implementation_sha256"]=hashlib.sha256((HERE/"stable_choices.py").read_bytes()).hexdigest()
        dump(folder/(row["h"]+".json"),row)
        print(row["who"],row["lv"],row["lane"],row["old_cpu"],row["indexed_cpu"],flush=True)


def collect(folder,dest):
    version=hashlib.sha256((HERE/"stable_choices.py").read_bytes()).hexdigest()
    cases=[json.loads(p.read_bytes()) for p in sorted(folder.glob("*.json"))]
    if any(r["implementation_sha256"]!=version or r["reference"]!=r["actual"] for r in cases):
        raise ValueError("mixed accelerator or mismatched whole-card controls")
    tests,flags=boundaries()
    by_level=defaultdict(list)
    for row in cases:
        if row["old_cpu"] and row["cls"] in ("Bard","Wizard","Sorcerer") and row["lv"]>=17:
            by_level[row["cls"],row["lv"]].append(row)
    enabled=sorted([c,l] for (c,l),group in by_level.items()
                   if sum(r["indexed_cpu"] for r in group)<.88*sum(r["old_cpu"] for r in group))
    if len(cases)<8 or not any(r["party_changed"] for r in cases) or not any(r["paid"] for r in cases):
        raise ValueError("positive paid, conditional and retained controls must precede adoption")
    proof={"implementation_sha256":version,"guards":GUARDS,"exact_randomized_choices":tests,
           "boundaries":flags,"controls":cases,"enabled":enabled}
    dump(dest,proof)
    return proof


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("parts",type=Path)
    p.add_argument("inputs",nargs="*")
    p.add_argument("--out",type=Path)
    p.add_argument("--old-if-missing",action="store_true")
    a=p.parse_args()
    if a.inputs:receipt_parts(a.inputs,a.parts,a.old_if_missing)
    if a.out:print(collect(a.parts,a.out)["enabled"])
