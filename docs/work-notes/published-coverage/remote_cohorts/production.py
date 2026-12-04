"""Dispatch unattended heavy ordinary Paladin cards while the original Windows scheduler continues."""
import argparse
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import time
import zlib

from broker import Staging, canon, readonly
from capsule import pack, prepare, sheet_parts
from commit import commit_stage,validated_controls
from flow import run
from lease import idle_official_level
from missing import ColdSampler,DrawBudget
from official_damage_barbs_full import revision
from official_damage_barbs_inputs import SCRATCH,OUT,entry,key_digest,original
from official_damage_barbs_null import observed
from official_damage_barbs_run import archived
from dpr.resource_matrix.subclasses.adoption import probabilities
from dpr.resource_matrix.subclasses.catalog import catalog
from reference import original_card


def dump(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf8")
    os.replace(tmp,path)


def stamp():
    return datetime.now(timezone.utc).isoformat()


def prior_donor(card, keys):
    before="bafe201038edc02119792d68561afd28d1857d1ddf307959a3d3b98c1d8506c3"
    cls,lv=card["cls"],card["lv"]
    path=SCRATCH/("full-"+before[:16])/f"{cls}-{lv}.sqlite3"
    proof=OUT/"official-barbs-dpr-order-proof.json"
    if not path.is_file() or not proof.is_file() or card["own"]:
        return False
    doc=json.loads(proof.read_bytes())
    if doc.get("dice")!=card["dice"] or doc.get("oldFull")!=before or not doc.get("unpaidCommonForBothTestedCards"):
        return False
    if any(entry(k,lv)[0] for k in archived(cls,lv) if (k,lv,"close_sustained") in original()):
        return False
    parent=key_digest([before,card["dice"],cls,lv,repr(keys[card["lane"]]),"external",False,""])
    with readonly(path) as db:
        return bool(db.execute("SELECT 1 FROM measured WHERE k=?",(parent,)).fetchone())


def candidates(level):
    specs=[s for s in catalog() if s.cls=="Paladin"]
    favored=["Noble Genies","Crown","Vengeance","Conquest"]
    specs.sort(key=lambda s:(favored.index(s.short) if s.short in favored else len(favored),s.key))
    wanted=SCRATCH/("full-"+revision()[:16])
    cache=wanted/f"Paladin-{level}.sqlite3"
    if not cache.is_file():
        return
    with readonly(cache) as db:
        for spec in specs:
            if (wanted/(key_digest(spec.key)[:18]+f"-{level}.json.gz")).is_file():
                continue
            opts=probabilities("Paladin",level,spec)
            order=["evocation@early_dual","ordinary@early_dual","ordinary@late_dual","ordinary@shield"]
            for option in dict.fromkeys([*order,*sorted(opts,key=opts.get,reverse=True)]):
                if opts.get(option,0)<=0:
                    continue
                cls,s,ports,world,keys=sheet_parts(spec.key,level,option)
                for lane in ("close_sustained","ranged_sustained","close_burst","ranged_burst"):
                    # Native evidence of an actual successful enemy roll keeps
                    # canonical null inheritance out of the general solver.
                    if len(ports[lane])<150 or not observed(ports[lane]):
                        continue
                    card=prepare(spec.key,level,option,lane)
                    h=card["hash"]
                    if db.execute("SELECT 1 FROM measured WHERE k=?",(h,)).fetchone() or prior_donor(card,keys):
                        continue
                    yield card


def settle(card,release,working,timeout,pay_limit,qualified,*,force_reference=False):
    h=card["hash"]
    folder=working/"cards"/h
    folder.mkdir(parents=True,exist_ok=True)
    if (folder/"receipt.json").is_file():
        merged=commit_stage(folder,locked=True)
        dump(folder/"commit.json",merged)
        return h,merged
    (folder/"input.json.gz").write_bytes(pack(card))
    meta=json.loads((folder/"claim.json").read_bytes()) if (folder/"claim.json").is_file() else {
        "started":stamp(),"release":release.name,"key":{k:card[k] for k in ("hash","who","cls","lv","lane","option","own","fee","rules","dice","policy")}}
    if meta["release"]!=release.name or meta["key"]["hash"]!=h:
        raise ValueError("earlier work directory belongs to a different fixed card")
    meta.setdefault("attempts",[]).append(stamp())
    dump(folder/"claim.json",meta)
    stage=Staging(folder/"staged.sqlite3")
    controls=validated_controls(working,release.name,card["dice"],card["rules"],card["policy"]) if qualified else []
    chosen_check=force_reference or not controls or int(h[:6],16)%16==0
    sampler=ColdSampler(folder/"verified-dice.sqlite3",pay_limit,check_stride=32 if controls else 1)
    try:
        resumed=stage.db.execute("SELECT payload_sha,payload FROM leases WHERE h=? AND payload_sha IS NOT NULL",(h,)).fetchone()
        if resumed is None:
            # This coordinator already holds the standard class-level mutex.
            # A prior coordinator without that lock can no longer publish its token.
            orphan=stage.db.execute("SELECT token FROM leases WHERE h=? AND payload_sha IS NULL",(h,)).fetchone()
            if orphan:
                stage.release(card,orphan[0])
            meta["already_paid_at_entry"]=dict(sampler.db.execute("SELECT n,count(*) FROM proofs GROUP BY n"))
            accelerator=None
            active=working/"selection-active.json"
            if active.is_file():
                from stable_choices import qualified
                option=json.loads(active.read_bytes())
                local=working/"selection-packages"/option["accelerator"]/"root/choice-order-controls.json"
                if option["base"]==release.name and (card["cls"],card["lv"]) in qualified(local):
                    accelerator=option["accelerator"]
            stats,result=run(card,release,stage,timeout,cold_sampler=sampler,accelerator=accelerator)
            dump(folder/"solver.json",stats)
        else:
            receipt=stage.db.execute("SELECT meta FROM receipts WHERE h=?",(h,)).fetchone()
            result=json.loads(zlib.decompress(receipt[0])) if receipt else {"sha256":resumed[0]}
            if receipt and (result.get("code")!=release.name or result.get("sha256")!=resumed[0]):
                raise ValueError("the resumed lease belongs to another worker release")
            result["payload"]=json.loads(zlib.decompress(resumed[1]))
            stats=json.loads((folder/"solver.json").read_bytes()) if (folder/"solver.json").is_file() else {
                "answer":resumed[0],"note":"accepted lease recovered; timing unavailable"}
        check={}
        if chosen_check:
            check,payload=original_card(card,folder/"verified-dice.sqlite3")
            if canon(payload)!=canon(result["payload"]) or check["sha256"]!=result["sha256"]:
                raise ValueError("Windows reference differs from the returned full projection")
        meta.update(remote=stats,reference=check,absolute_equal=True if chosen_check else None,
                    qualified_controls=controls,physical_check_stride=sampler.check_stride,
                    paid=dict(sampler.db.execute("SELECT n,count(*) FROM proofs GROUP BY n")),
                    paid_this_attempt=dict(sampler.controls),independently_checked_this_attempt=dict(sampler.tested),sample_wall=sampler.wall,
                    independent_original_node_control_wall=sampler.control_wall,finished=stamp())
        dump(folder/"receipt.json",meta)
        merged=commit_stage(folder,locked=True)
        dump(folder/"commit.json",merged)
        return h,merged
    finally:
        sampler.close()
        stage.db.close()


def main(a):
    a.work.mkdir(parents=True,exist_ok=True)
    completed=0
    queues={lv:None for lv in a.levels}
    retry={}
    failures={}
    while True:
        progress=busy=0
        for level in a.levels:
            if (a.work/"STOP").exists():return
            with idle_official_level("Paladin",level) as acquired:
                if not acquired:
                    busy+=1
                    continue
                if queues[level] is None:
                    queues[level]=candidates(level)
                card=retry.pop(level,None)
                if card is None:
                    card=next(queues[level],None)
                if card is None:continue
                try:
                    h,info=settle(card,a.release,a.work,a.timeout,a.pay_limit,a.qualified)
                except (DrawBudget,EOFError,BrokenPipeError,ConnectionError) as exc:
                    h=card["hash"]
                    failures[h]=failures.get(h,0)+1
                    dump(a.work/"cards"/h/"retry.json",{"attempts":failures[h],"when":stamp(),"error":str(exc)})
                    if failures[h]>2:raise
                    retry[level]=card
                    busy+=1
                    continue
                completed+=1
                progress+=1
                print(stamp(),card["who"],level,card["option"],card["lane"],h,info,flush=True)
                if a.limit and completed>=a.limit:return
        if not progress:
            print(stamp(),"no currently free eligible level",flush=True)
            if a.once or not busy:return
            time.sleep(60)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("release",type=Path)
    p.add_argument("work",type=Path)
    p.add_argument("--levels",type=int,nargs="+",default=[16,18,15,17,14,13,12,11,10])
    p.add_argument("--limit",type=int,default=0)
    p.add_argument("--timeout",type=int,default=600)
    p.add_argument("--pay-limit",type=int,default=50000)
    p.add_argument("--once",action="store_true")
    p.add_argument("--qualified",action="store_true",help="Use two adopted full heavy comparisons and continue deterministic direct audits")
    main(p.parse_args())
