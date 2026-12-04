"""Measure personal reactions and their paid official class comparator for published core-class branches."""
import argparse
import hashlib
import json
import os
import subprocess
from library import HERE,CORE,TMP,stable,write,write_bytes
from prepare import readzip,writezip
from parity_inputs import WORK as MAIN,GROUPS
from barbs_profiles import normalize_profile
from run_trial import digest


WORK=TMP/"branch-personal-harm"
BASE="f756531312ea179d91"
NORMAL="@harm-base"
PAID="@harm-paid"
EARLY="@harm-current"
SEEDS=(1639701,6757021)


def freeze():
    signed=json.loads((MAIN/"manifests"/(BASE+".json")).read_text("utf8"))
    runtime=WORK/"engine"
    previous=WORK/"engine.json"
    def archive(tag,files):
        saved=WORK/"engines"/tag
        for n,h in files.items():
            old=runtime/n
            if digest(old)!=h:raise ValueError(("unmatched physical executable",old))
            dst=saved/n;dst.parent.mkdir(parents=True,exist_ok=True)
            if not dst.is_file():write_bytes(dst,old.read_bytes())
            if digest(dst)!=h:raise ValueError(("incorrect immutable physical snapshot",dst))
    if previous.is_file():
        old=json.loads(previous.read_text("utf8"));archive(old["engine"],old["files"])
    for name,h in signed.items():
        before=MAIN/"engines"/BASE/name
        if digest(before)!=h:raise ValueError(("incorrect common physical engine",name))
        target=runtime/name;target.parent.mkdir(parents=True,exist_ok=True)
        if name=="tier-adventure-days/trial/barbs.mjs":
            code=before.read_text("utf8");start="export function sccSuccess(day,e){\n  const face=e.face;"
            if code.count(start)!=1:raise ValueError("changed reaction entrance")
            guarded=start+"\n  if(day.sccRollEligible&&!day.sccRollEligible(e.target,e))return face;"
            write_bytes(target,code.replace(start,guarded).encode("utf8"))
        else:
            src=HERE/"harm.mjs" if name=="published-coverage/harm.mjs" else before
            write_bytes(target,src.read_bytes())
    files={k:digest(runtime/k) for k in signed}
    if {k for k in signed if signed[k]!=files[k]}!={"published-coverage/harm.mjs","tier-adventure-days/trial/barbs.mjs"}:
        raise ValueError("unexpected change to the common combat engine")
    helper="published-coverage/barbs_roll_subject.mjs"
    write_bytes(runtime/helper,(HERE/"barbs_roll_subject.mjs").read_bytes());files[helper]=digest(runtime/helper)
    mark=hashlib.sha256(json.dumps(files,sort_keys=True).encode()).hexdigest()[:18]
    archive(mark,files)
    write_bytes(WORK/"engine.json",json.dumps({"parent":BASE,"engine":mark,"files":files},sort_keys=True).encode())
    return mark


def prepare():
    freeze();source=TMP/"barbs/inputs-annotated/official"
    for g in GROUPS:
        dest=WORK/g;dest.mkdir(parents=True,exist_ok=True)
        for name in ("world.json.gz","targets.json"):write_bytes(dest/name,(MAIN/g/name).read_bytes())
    for lv in range(1,21):
        official=readzip(source/f"level-{lv}.json.gz")
        plan=readzip(TMP/"barbs/policies/official/standard"/f"level-{lv}.json.gz")
        for g in GROUPS:
            original=readzip(MAIN/g/f"level-{lv}.json.gz");pool=[];indices={};families={}
            always=["Ref",*CORE];shares={cls:float(plan["weights"].get(cls,0)) for cls in CORE}
            def add(key,document,who):
                draw=[]
                for ids,mass in document["families"][who][0][0]:
                    # The physical panel uses the first fixed action card from
                    # this particular cold draw, just as harm.mjs does.
                    sheet=normalize_profile(document["profiles"][ids[0]],"on")
                    sig=stable(sheet)
                    if sig not in indices:
                        indices[sig]=len(pool);pool.append(sheet)
                    draw.append([[indices[sig]],mass])
                if abs(sum(v[1] for v in draw)-1)>1e-9:raise ValueError(("unbalanced cold card",lv,key))
                families[key]=[[draw]]
            for k,options in original["families"].items():
                first=options[0][0][0][0][0]
                if k=="Ref" or original["profiles"][first]["cls"] in CORE:add(k,original,k)
            for cls,p in shares.items():
                ordinary=cls+NORMAL;add(ordinary,official,cls);always.append(ordinary)
                if p:
                    funded=cls+PAID;add(funded,official,cls+"@paid-drops");always.append(funded)
            payload={"lv":lv,"gearWeights":original["gearWeights"],"families":families,"profiles":pool,
                     "personalReference":{"always":always,"shares":shares}}
            writezip(WORK/g/f"level-{lv}.json.gz",payload)
        print("prepared",lv,flush=True)


def measure(levels,groups=GROUPS):
    engine=json.loads((WORK/"engine.json").read_text("utf8"));runtime=WORK/"engines"/engine["engine"]
    if any(digest(runtime/f)!=h for f,h in engine["files"].items()):raise ValueError("unmatched certified event source")
    for lv in levels:
        for g in groups:
            base=WORK/g;inputs={n:digest(base/n) for n in ("world.json.gz","targets.json",f"level-{lv}.json.gz")}
            for rep,seed in enumerate(SEEDS):
                rel=f"batches/full/standard/harm{rep}";f=base/rel/f"level-{lv}.json.gz"
                receipt=f.with_name(f"level-{lv}.receipt.json")
                job={"engine":engine["engine"],"input":inputs,"lv":lv,"seed":seed,"n":1024,"group":g}
                if receipt.exists() and f.exists():
                    previous=json.loads(receipt.read_text("utf8"));old_hash=digest(f)
                    if previous=={"job":job,"result":old_hash}:continue
                    if previous.get("result")==old_hash:
                        prior=WORK/"superseded"/previous["job"]["engine"]/g/rel
                        prior.mkdir(parents=True,exist_ok=True)
                        write_bytes(prior/f.name,f.read_bytes());write_bytes(prior/receipt.name,receipt.read_bytes())
                subprocess.run(["node",str(runtime/"published-coverage/harm.mjs"),f"levels={lv}","n=1024",f"seed={seed}",
                                "folder="+rel],env={**os.environ,"DND5R_TRIAL_CACHE":str(base),"DND5R_BARBS":"on"},check=True)
                raw=readzip(f)
                if (raw["n"],raw["seed"],raw["lv"])!=(1024,seed,lv):raise ValueError(("different confirmation",f))
                if len(raw["observed"])!=len(raw["all"]):raise ValueError(("missing paid reaction trace",f))
                write_bytes(receipt,json.dumps({"job":job,"result":digest(f)},sort_keys=True).encode())

def early():
    """Roll each complete current class once and reuse it for explicitly identical early characters."""
    dest=WORK/"early";dest.mkdir(parents=True,exist_ok=True)
    for name in ("world.json.gz","targets.json"):write_bytes(dest/name,(WORK/"production"/name).read_bytes())
    for lv in (1,2):
        raw=readzip(WORK/"production"/f"level-{lv}.json.gz");cards=raw["families"]
        choices={"Ref":cards["Ref"]};shares=raw["personalReference"]["shares"]
        for cls,p in shares.items():
            current=[(ids,w*(1-p)) for ids,w in cards[cls+NORMAL][0][0]]
            if p:current.extend((ids,w*p) for ids,w in cards[cls+PAID][0][0])
            choices[cls+EARLY]=[[current]]
        raw["families"]=choices;raw["personalReference"]["always"]=list(choices)
        writezip(dest/f"level-{lv}.json.gz",raw)
    measure((1,2),("early",))

def check_orders():
    lv=1;g="production";seed=SEEDS[0];base=WORK/g
    signature=json.loads((WORK/"engine.json").read_text("utf8"))["engine"]
    program=WORK/"engines"/signature/"published-coverage/harm.mjs"
    primary="Bard"+NORMAL;old="Bard"
    normal=readzip(base/"batches/full/standard/harm0/level-1.json.gz")
    def cells(doc,k):
        return {r[1]:(tuple(r[2:]),tuple(v[2:])) for r,v in zip(doc["all"],doc["observed"],strict=True)
                if r[0]==k and r[:2]==v[:2]}
    source=readzip(base/"level-1.json.gz")
    for k in (old,primary):
        share=sum(mass for ids,mass in source["families"][k][0][0]
                  if "Dissonant Whispers" in source["profiles"][ids[0]]["known"] and
                     "Silvery Barbs" in source["profiles"][ids[0]]["known"])
        if share:raise ValueError(("paid and displaced spell on one ordinary sheet",k,share))
    if normal["funding"][old]!=0 or normal["funding"][primary]!=.25:
        raise ValueError("changed registered control for the Bard preparation regression")
    if cells(normal,old)["ranged_burst"][0][:2]==cells(normal,primary)["ranged_burst"][0][:2]:
        raise ValueError("the paid Bard preparation made no observable difference in its known positive case")
    ledger=[]
    for ix,order in enumerate(((primary,),(old,),(primary,old),(old,primary))):
        folder=f"verification/order-{ix}"
        subprocess.run(["node",str(program),f"levels={lv}","n=1024",f"seed={seed}","keys="+"|".join(order),"folder="+folder],
                       env={**os.environ,"DND5R_TRIAL_CACHE":str(base),"DND5R_BARBS":"on"},check=True)
        check=readzip(base/folder/"level-1.json.gz")
        for k in order:
            original=cells(normal,k);again=cells(check,k)
            if len(original)!=6 or original!=again:raise ValueError(("character inherited another card's actions",k,order))
            ledger.extend((k," / ".join(order),l,normal["funding"][k],*v[0][:2],signature) for l,v in original.items())
    write(MAIN/"results/parity-branch-harm-order.csv",["身份","运行顺序","lane","已备份额","N","own","执行版本"],ledger)
    return len(ledger)


def extend_early(g,lv,rep,raw,aliases):
    if lv>2:return raw,{}
    path=WORK/"early/batches/full/standard"/f"harm{rep}"/f"level-{lv}.json.gz"
    ref=readzip(path);receipt=json.loads(path.with_name(f"level-{lv}.receipt.json").read_text("utf8"))
    if receipt["result"]!=digest(path) or (ref["n"],ref["seed"])!=(raw["n"],raw["seed"]):
        raise ValueError(("unmatched early parent sampling",g,lv,rep))
    names={k:cls for group,l,k,cls,_ in aliases if (group,l)==(g,lv) and k in raw["funding"]}
    rows={(r[0],r[1]):r for r in raw["all"]}
    traces={(r[0],r[1]):r for r in raw["observed"]}
    parents={(r[0],r[1]):r for r in ref["all"]};events={(r[0],r[1]):r for r in ref["observed"]}
    from dpr.resource_matrix.model import LANES
    for k,cls in names.items():
        parent=cls+EARLY;raw["funding"][k]=ref["funding"][parent]
        for lane in LANES:
            rows[k,lane]=[k,*parents[parent,lane][1:]]
            traces[k,lane]=[k,*events[parent,lane][1:]]
    return {**raw,"all":list(rows.values()),"observed":list(traces.values()),"earlyParentResult":receipt["result"]},names


def reported_reactions(record,observed):
    # If the ordinary itinerary reproduces the result, ownership and sampling
    # error, it is also available at the higher budget. Keep the other policy's
    # observed expenditure separately, including casts that gained zero AoE HP.
    ordinary=(record[2],record[4],record[6],record[7])==(record[3],record[5],record[8],record[9])
    usual,extra=observed[:3],observed[3:]
    return (int(ordinary),*usual,*(usual if ordinary else extra),*extra)


def publish(levels=range(1,21)):
    from parity_preclass import PATH
    engine=json.loads((WORK/"engine.json").read_text("utf8"))
    aliases=json.loads(PATH.read_text("utf8"))["aliases"]
    tasks=[];adoption=[];raw_evidence=[];refs=[];checked=0
    for g in GROUPS:
        for lv in levels:
            data=readzip(WORK/g/f"level-{lv}.json.gz");always=set(data["personalReference"]["always"])
            for rep in (0,1):
                base=f"standard/harm{rep}/level-{lv}.json.gz";f=WORK/g/"batches/full"/base
                receipt=json.loads(f.with_name(f"level-{lv}.receipt.json").read_text("utf8"))
                if digest(f)!=receipt["result"] or receipt["job"]["engine"]!=engine["engine"]:raise ValueError(("incomplete paid harm receipt",f))
                raw=readzip(f);before=readzip(MAIN/g/"batches/complete"/base)
                raw,early_names=extend_early(g,lv,rep,raw,aliases)
                if early_names:
                    f=WORK/"resolved"/g/"batches/full"/base;writezip(f,raw)
                    new_proof={**receipt,"result":digest(f),"inputResult":receipt["result"],"earlyParentResult":raw["earlyParentResult"]}
                    write_bytes(f.with_name(f"level-{lv}.receipt.json"),json.dumps(new_proof,sort_keys=True).encode())
                old={(r[0],r[1]):r for r in before["all"]};observed={(r[0],r[1]):r[2:] for r in raw["observed"]}
                new={(r[0],r[1]):r for r in raw["all"]}
                required=always|set(early_names)|{k for k,p in raw["funding"].items() if p>0}
                if len(new)!=6*len(required) or required!={k for k,l in new}:raise ValueError(("unmatched physical cards",g,lv))
                for k in sorted(required):
                    if k in ("Ref",*CORE):
                        if raw["funding"][k]==0 and any(v!=old[key] for key,v in new.items() if key[0]==k):
                            raise ValueError(("unchanged comparator was altered",g,lv,k))
                        checked+=1
                        if raw["funding"][k]==0:continue
                    tasks.append(dict(env="standard",file=f.relative_to(TMP).as_posix(),group=g,key=k,kind=f"harm{rep}",lv=lv))
                for key,record in new.items():
                    k,l=key
                    if key in old:
                        old_n,old_own=old[key][2:4]
                        if raw["funding"][k] or any(observed[key]) or k in early_names:
                            raw_evidence.append((g,lv,k,l,rep,raw["funding"][k],old_n,old_own,*record[2:4],
                                                 *reported_reactions(record,observed[key])))
                    elif k.endswith((NORMAL,PAID)):
                        refs.append((g,lv,k,l,rep,*record[2:4],*reported_reactions(record,observed[key])))
                    else:raise ValueError(("undefined new comparison seat",k))
                if not rep:adoption.extend((g,lv,k,p,k in required) for k,p in sorted(raw["funding"].items()))
    complete=set(levels)==set(range(1,21))
    output=MAIN/("results" if complete else "verification/branch-harm")
    output.mkdir(parents=True,exist_ok=True)
    write(output/"parity-branch-harm-eligibility.csv.gz",["人物组","等级","身份","冷启无物品时持有银光份额","实际重测"],adoption)
    trace=["own同值采用日常打法","N施放","N逆转","N自己耗优势","own采用打法施放","own采用打法逆转","own采用打法自己耗优势",
           "own候选试投施放","own候选试投逆转","own候选试投自己耗优势"]
    write(output/"parity-branch-harm-observations.csv.gz",["人物组","等级","身份","lane","确认","已备份额","原N","原own","新N","新own",*trace],raw_evidence)
    write(output/"parity-branch-harm-class-seats.csv.gz",["人物组","等级","固定本职卡","lane","确认","N","own",*trace],refs)
    manifest=WORK/("affected.json" if complete else "verification/affected.json")
    manifest.parent.mkdir(parents=True,exist_ok=True)
    write_bytes(manifest,json.dumps({"parentEngine":BASE,"engine":engine["engine"],"controls":["Ref",*CORE],
                "tasks":tasks,"checkedSourceSeats":checked},ensure_ascii=False,sort_keys=True).encode())
    print(len(adoption),"checked level seats;",len(raw_evidence),"paired affected lane observations;",len(refs),"class comparisons",flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("stage",choices=("prepare","rules","measure","early","check","publish","start"))
    p.add_argument("--levels",type=int,nargs="+",default=list(range(1,21)));a=p.parse_args()
    if a.stage in ("prepare","start"):prepare()
    if a.stage=="rules":print(freeze())
    if a.stage in ("measure","start"):measure(a.levels)
    if a.stage in ("early","start"):early()
    if a.stage=="check":print(check_orders(),"paid-card order controls")
    if a.stage=="publish":publish(a.levels)
