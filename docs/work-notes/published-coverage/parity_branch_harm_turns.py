"""Check whether the companion's own turn can change any paid personal reaction in this cohort."""
import hashlib,json,os,subprocess
from library import HERE,write,write_bytes
from prepare import readzip
from parity_branch_harm import WORK,SEEDS
from parity_inputs import WORK as MAIN,GROUPS
from run_trial import digest


def verify_scope(previous,current):
    if previous==current:return
    changes=(
        ("day.at++;actor.round();day.areaAttempted=false;",
         "day.at++;day.areaAttempted=false;\n    const earlierPet=day.canBarb&&pets.some(pet=>pet.kind==='wolf'&&pet.init>ownerInit);\n    if(!earlierPet)actor.round();"),
        ("    if(day.canBarb)barbsTurn(day,0);\n    const available=",
         "    if(earlierPet)actor.round();\n    if(day.canBarb)barbsTurn(day,0);\n    const available="),
        ("    if(ch?.pet)finishCommandedTurn(day,0,foes,assist);",
         "    if(ch?.pet){\n      if(day.canBarb)barbsTurn(day,'commanded companion');\n      finishCommandedTurn(day,0,foes,assist);\n      if(day.canBarb)barbsTurn(day,0);\n    }"),
    )
    for before,after in changes:
        if previous.count(before)!=1:raise ValueError("the companion-only physical witness no longer fits the source")
        previous=previous.replace(before,after)
    if previous!=current:raise ValueError("other physical rules changed and require their own measured scope")


def certify():
    signed=json.loads((WORK/"engine.json").read_text("utf8"))
    source=WORK/"engines"/signed["engine"];area=WORK/"turn-order";runtime=area/"engine"
    files={}
    for name,h in signed["files"].items():
        base=source/name
        if digest(base)!=h:raise ValueError(("unmatched charged-actor source",base))
        out=runtime/name;out.parent.mkdir(parents=True,exist_ok=True)
        if name=="published-coverage/harm.mjs":
            actual=HERE/"harm.mjs";verify_scope(base.read_text("utf8"),actual.read_text("utf8"));data=actual.read_bytes()
        else:data=base.read_bytes()
        write_bytes(out,data);files[name]=digest(out)
    signature=hashlib.sha256(json.dumps(files,sort_keys=True).encode()).hexdigest()[:18]
    receipts=[];comparisons=[];paths={}
    for group in GROUPS:
        pop=WORK/group
        for level in range(1,21):
            cards=readzip(pop/f"level-{level}.json.gz")
            eligible=set()
            for k,draw in cards["families"].items():
                for ids,weight in draw[0][0]:
                    if weight<=0:continue
                    pub=cards["profiles"][ids[0]].get("publication",{})
                    if pub.get("chassis",{}).get("pet") or any(r.get("actor")=="independentInitiativeCompanion"
                                                              for r in pub.get("rules",[])):
                        eligible.add(k);break
            for rep,seed in enumerate(SEEDS):
                f=pop/"batches/full/standard"/f"harm{rep}"/f"level-{level}.json.gz"
                old=readzip(f);proof=json.loads(f.with_name(f"level-{level}.receipt.json").read_text("utf8"))
                if proof["job"]["engine"]!=signed["engine"] or proof["result"]!=digest(f):raise ValueError(("unfinished common harm",f))
                keys=sorted(k for k in eligible if old["funding"].get(k,0)>0)
                if not keys:
                    receipts.append((group,level,rep,0,0,"没有同时具备银光和这类伙伴的固定角色卡"));continue
                folder=f"verification/companion-{signature}/harm{rep}"
                result=pop/folder/f"level-{level}.json.gz";receipt=result.with_name(f"level-{level}.receipt.json")
                job={"source":proof["result"],"keys":keys,"engine":signature,"n":old["n"],"seed":seed}
                if not (result.is_file() and receipt.is_file() and json.loads(receipt.read_text("utf8"))=={"job":job,"result":digest(result)}):
                    subprocess.run(["node",str(runtime/"published-coverage/harm.mjs"),f"levels={level}",f"n={old['n']}",
                                    f"seed={seed}","folder="+folder,"keys="+"|".join(keys)],
                                   env={**os.environ,"DND5R_TRIAL_CACHE":str(pop),"DND5R_BARBS":"on"},check=True)
                    write_bytes(receipt,json.dumps({"job":job,"result":digest(result)},sort_keys=True).encode())
                after=readzip(result)
                for col in ("all","observed"):
                    before={(r[0],r[1]):r[2:] for r in old[col] if r[0] in keys}
                    again={(r[0],r[1]):r[2:] for r in after[col]}
                    if len(before)!=6*len(keys) or before!=again:raise ValueError(("companion timing changes a physical result",group,level,rep,col))
                result_hash=digest(result);paths[result.relative_to(WORK).as_posix()]=result_hash
                paths[receipt.relative_to(WORK).as_posix()]=digest(receipt)
                receipts.append((group,level,rep,len(keys),len(after["all"]),result_hash))
                comparisons.extend((group,level,rep,k) for k in keys)
    write(MAIN/"results/parity-branch-harm-companion-turns.csv",["人物组","等级","确认","持术且有伙伴的身份数","实测一致的分项数","原始结果SHA256或等价条件"],receipts)
    write_bytes(area/"run.json",json.dumps({"parentEngine":signed["engine"],"engine":signature,"files":files,
                "inputsAndResults":paths,"paidCharacterConfirmations":len(comparisons),"equal":True},sort_keys=True).encode())
    return sum(r[4] for r in receipts)


if __name__=="__main__":print(certify(),"matched paid companion lane observations",flush=True)
