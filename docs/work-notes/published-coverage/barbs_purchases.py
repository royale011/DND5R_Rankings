"""Real paid alternatives. They are measured separately from the registered adoption priors."""
import copy
import json
import shutil
from barbs_inputs import WORK, save, packed
from barbs_profiles import normalize_profile, SPELL, ORIGINAL, ALTERNATE
from library import write_bytes, write, TMP

THIRD={"Fighter/Eldritch Knight/XPHB":("Magic Missile","Absorb Elements","Find Familiar"),
       "Rogue/Arcane Trickster/XPHB":("Disguise Self","Silent Image","Find Familiar"),
       "Monk/Warrior of the Mystic Arts/AU":("Magic Missile","Fog Cloud","Feather Fall")}
MAGUS="Magus/Arcane Order/Magus2024"
OCCULTIST="Monster Hunter/Occultist Guild/GrimHollowPG24"
EVOCATION={"Chromatic Orb","Shatter","Fireball","Vitriolic Sphere","Wall of Force"}
CASTERS=("Artificer","Bard","Cleric","Druid","Paladin","Ranger","Sorcerer","Warlock","Wizard")


def update(raw,part,remove=(),add=()):
    raw[part]=list(dict.fromkeys([*(v for v in raw.get(part,()) if v not in remove),*add]))


def substitute(raw,remove,add,ordinary):
    replace=copy.deepcopy(raw)
    update(replace,"known",(remove,),(add,))
    if ordinary:update(replace,"releasable",(remove,),(add,))
    if replace.get("publication"):
        update(replace["publication"],"innateKnown",(remove,),(add,))
    if raw["cls"]=="Wizard":
        for q in ("shortBook","longBook","flex"):update(replace,q,(remove,),())
    return replace


def add_grant(p,name,kind):
    update(p,"known",add=(name,));update(p,kind,add=(name,))
    if p.get("publication"):update(p["publication"],"innateKnown",add=(name,))


def select(key,r,kind):
    r=normalize_profile(r,"on");r={k:v for k,v in r.items() if k not in ("barbsPayment","barbsSource")}
    c,l=r["cls"],r["level"]
    chosen=set(r["releasable"])
    if kind=="ordinary":
        if SPELL in r["known"]:return None
        if key in THIRD and l>=3:pool=THIRD[key]
        elif key==OCCULTIST and l>=3:pool=("Magic Missile","Burning Hands","Find Familiar","Shield")
        elif c=="Spellcaster Sidekick" and any(m in r.get("mode","") for m in ("mage","prodigy")):
            pool=("Magic Missile","Dissonant Whispers","Healing Word","Burning Hands","Shield")
        elif c in ORIGINAL:pool=(ORIGINAL[c],*ALTERNATE[c])
        else:return None
        payer=next((x for x in pool if x in chosen),"")
        if not payer:return None
        on=substitute(r,payer,SPELL,True)
        return r,on,r,payer
    if kind=="savant":
        if key!=MAGUS or l<7:return None
        payer="Web" if l<9 else "Hypnotic Pattern" if l<17 else "Passwall"
        if payer not in r["known"] or payer in chosen:return None
        return r,substitute(r,payer,SPELL,False),r,payer
    if kind=="fey":
        if not r.get("evocation") or l<4 or key not in (*CASTERS,*THIRD):return None
        # Only the actual mental half-feat investment is replaced. Independently prepared spells are retained.
        retained=chosen|set(r["free"])|set(r["arcanum"])|set(r["mastery"])
        if r.get("publication"):retained.update(r["publication"]["innateKnown"])
        lost=EVOCATION-retained
        result=[]
        for extra in (SPELL,"Bless"):
            p=copy.deepcopy(r);p["evocation"]=False;update(p,"known",lost,())
            for n in ("Misty Step",extra):add_grant(p,n,"free")
            result.append(p)
        return r,*result,"Evocation Adept／对应精神属性的半专长名额"
    if kind=="rote":
        if c not in ORIGINAL or l<19 or key!=c:return None
        pair=[]
        for rote in (SPELL,"Charm Person"):
            p=copy.deepcopy(r)
            add_grant(p,rote,"mastery");add_grant(p,"Mass Suggestion","free")
            if rote==SPELL:p["barbsRote"]=True
            pair.append(p)
        # Both alternatives spend the same epic investment. No baseline acquisition prior is extrapolated.
        return pair[1],pair[0],pair[1],"同一附魔学派宗师：常式魅惑人类／招牌群体暗示术"
    if kind=="staff":
        if key not in (*CASTERS,*THIRD) or "web" not in r["gear"] or not any(r["slots"]):return None
        on=copy.deepcopy(r);update(on,"gear",("web",),("sccEnspelledStaff",))
        return r,on,r,"蛛网魔杖：换成同稀有度、同一施法者同调位与持用手的银光附法法杖"
    return None


def build():
    from parity_inputs import annotate_profile
    keys=(*CASTERS,*THIRD)
    jobs=[];ledger=[]
    target=WORK/"inputs/purchases";target.mkdir(exist_ok=True,parents=True)
    for lv in (3,4,5,9,13,17,19,20):
        primary=packed(WORK/"inputs-annotated/official"/f"level-{lv}.json.gz")
        ext=packed(TMP/"parity/production"/f"level-{lv}.json.gz")
        # Use the expanded world because this sensitivity includes named Magus and Monster Hunter features.
        if lv==3:shutil.copyfile(TMP/"final-production/world.json.gz",target/"world.json.gz")
        a=packed(WORK/"policies/official/standard"/f"level-{lv}.json.gz")
        b=packed(WORK/"policies/final-production/standard"/f"level-{lv}.json.gz")
        result=dict(lv=lv,gearWeights=primary["gearWeights"],profiles=[],families={})
        plans={"days":[{},{}],"fields":{},"weights":{},"subjects":[],"purchase":True,"daySeeds":[870251,1208749]}
        cells={};links={}
        def add(v):
            identity=json.dumps(v,ensure_ascii=False,separators=(",",":"),sort_keys=True)
            if identity not in cells:cells[identity]=len(result["profiles"]);result["profiles"].append(v)
            return cells[identity]
        def source(key,kind,doc,policy):
            name=key+" :: "+kind if kind else key
            family=[];has=False
            for wi,stocks in enumerate(doc["families"][key]):
                transformed=[]
                for si,offers in enumerate(stocks):
                    draw=[];rate=0.;prices=set()
                    for ids,w in offers:
                        candidates=[];eligible=[]
                        for i in ids:
                            tag=(key,kind,i,wi==3)
                            if tag not in links:
                                raw=annotate_profile(doc["profiles"][i],wi);comp=select(key,raw,kind) if kind else None
                                if comp:
                                    old,on,off,fee=comp
                                    links[tag]=(add({**old,"barbsPurchase":{"legacy":old,"on":on,"off":off}}),fee)
                                else:links[tag]=(add(normalize_profile(raw,"on")),"")
                            ix,fee=links[tag];candidates.append(ix);eligible.append(bool(fee))
                            if fee:prices.add(fee)
                        if any(eligible):has=True;rate+=w
                        draw.append([candidates,w])
                    transformed.append(draw)
                    if kind:ledger.append([key,lv,kind,wi,si,rate," / ".join(sorted(prices))])
                family.append(transformed)
            if kind and not has:return
            result["families"][name]=family;plans["subjects"].append(name)
            for rep in (0,1):
                for q,row in policy["days"][rep].items():
                    k,di,s=q.rsplit("|",2)
                    if k==key:plans["days"][rep][f"{name}|{di}|{s}"]=row
            for q,row in policy["fields"].items():
                k,i,c,h=q.rsplit("|",3)
                if k==key:plans["fields"][f"{name}|{i}|{c}|{h}"]=row
        for key in ("Ref","Bard"):source(key,None,primary,a)
        for key in (*keys,MAGUS,OCCULTIST,"Spellcaster Sidekick"):
            doc,pol=(primary,a) if key in primary["families"] else (ext,b)
            if key not in doc["families"]:continue
            for k in ("ordinary","savant","fey","rote","staff"):source(key,k,doc,pol)
        save(target/f"level-{lv}.json.gz",result)
        save(WORK/"policies/purchases/standard"/f"level-{lv}.json.gz",plans)
        jobs.append(("purchases","standard",lv,len(plans["subjects"])))
    write_bytes(WORK/"purchase-jobs.json",json.dumps(jobs).encode())
    write("barbs-purchase-eligibility.csv.gz","身份 等级 路线 窗口 物品 实际可替换份额 被替代选择".split(),ledger)
    print("付费受控组",jobs,flush=True)


if __name__=="__main__":build()
