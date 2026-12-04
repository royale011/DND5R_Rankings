"""Price a visible archer within sixty feet against the same dated five-round winch trial."""
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
import argparse
import hashlib
import json
import subprocess
from barbs_inputs import WORK, save, packed
from barbs_control import has_prepared
from official_func_controls import source
from official_func_summary import SUBJECTS
from official_paid_choices import SHARES,paid_card
from legacy_checks import fieldpack,counterfactual
from library import HERE, read, write
from book_parents import register
from recon_cards import WINDOWS
from interventions import FIELDS

def engine():
    path=HERE.parent/"overall-score-trial/ward_rolls.mjs"
    text=path.read_text("utf8")
    def edit(old,new):
        nonlocal text
        if text.count(old)!=1:raise ValueError(("守闸原接口变动",old))
        text=text.replace(old,new)
    edit("let free=5,intercept=0","const sccGifts=new Set();let free=5,intercept=0")
    edit('if(k==="atonedshield")continue;',
         'if(k==="atonedshield")continue;\n        if(k==="scc"){active[e]=1;continue;}')
    edit('let raw=roll(1,20,s,r,who,stream,salt),modifier=conSave;',
         'let raw=roll(1,20,s,r,who,stream,salt),modifier=conSave;\n        if(sccGifts.delete(4))raw=Math.max(raw,roll(1,20,s,r,who,stream+741,salt));')
    edit('const save=roll(1,20,s,r,j,184,salt);',
         'let save=roll(1,20,s,r,j,184,salt);if(sccGifts.delete(j))save=Math.max(save,roll(1,20,s,r,j,886,salt));')
    edit('if(h.arrow&&h.shots[idx]!==20&&h.shots[idx]+6<ac)damage=0;', '''if(h.arrow&&h.shots[idx]!==20&&h.shots[idx]+6<ac)damage=0;
        for(let e=0;e<2&&damage>0&&h.arrow&&operatorHP>0&&!react;e++){
          const m=effects[e],face=h.shots[idx];
          if(m.kind!=="scc"||uses[e]<=0||face===1)continue;
          const danger=face===20||hp[j]<=maximum[j]/2||r===4;
          if(m.delay===1&&!danger)continue;
          uses[e]--;react=true;spent|=charges[m.resource]??0;
          const newFace=Math.min(face,roll(1,20,s,r,j,879,salt)),before=damage;
          if(newFace===1||newFace!==20&&newFace+6<ac)damage=0;
          else if(face===20&&newFace<20){
            const base=roll(DICE[t],FACES[t],s,r,j,4,salt)+FLAT[t];
            damage=h.focusTarget===j?Math.floor(1.5*base):base;
          }
          intercept+=before-damage;
          const candidates=targetOrder.filter(g=>failures[g]<3&&!sccGifts.has(g)&&h.dist[g]<=60);
          const patient=candidates.find(g=>hp[g]===0)||null;
          if(candidates.includes(0)&&hp[0]===0)sccGifts.add(0);
          else if(patient!==null)sccGifts.add(patient);
          else if(!sccGifts.has(4)&&(locked||effects.some((z,h)=>z.concentration&&active[h]===1)))sccGifts.add(4);
          else if(candidates.length)sccGifts.add(candidates[0]);
        }''')
    edit('if(a&&b&&(a.resource===b.resource', 'if(a&&b&&(a.kind==="scc"&&b.resource==="rage"||b.kind==="scc"&&a.resource==="rage"))return false;\n  if(a&&b&&(a.resource===b.resource')
    edit("for(let scene=0;scene<8;scene++)","for(let scene=0;scene<4;scene++)")
    folder=WORK/"ward";folder.mkdir(exist_ok=True,parents=True)
    file=folder/"ward-scc.mjs";file.write_text(text,"utf8")
    return file,hashlib.sha256(text.encode()).hexdigest()


def extra_moves(c):
    if not has_prepared(c) or not any(c.slots):return ()
    return tuple(("Silvery Barbs／用位","scc","slot","reaction",0,0,0,1,60,0,1,wait,0) for wait in (0,1))


def draw(key,lv):
    related=key.endswith(" [关联出版物]");k=key.removesuffix(" [关联出版物]")
    if k in SUBJECTS:
        for w,c in source.variants_of(k,lv):
            for window in WINDOWS:
                base=replace(c,window=window)
                alternatives=source.available_cards(base) if hasattr(base,"key") else (base,)
                fee=SHARES.get(c.cls,0.)
                if fee:yield w*fee/4,tuple(paid_card(x) for x in alternatives)
                yield w*(1-fee)/4,alternatives
    else:
        for w,c in counterfactual(k,lv,related):
            for window in WINDOWS:yield w/4,(replace(c,window=window),)


def level(args):
    lv,keys,script,version,n=args;register()
    move_ids={};shapes={};families={};spells={}
    for key in keys:
        family=Counter()
        for mass,group in draw(key,lv):
            if not any(extra_moves(c) for c in group):continue
            variants=[]
            for c in group:
                base,gate,_=fieldpack(c);more=extra_moves(c);ids=[]
                for q in (*base,*more):
                    if q not in move_ids:move_ids[q]=len(move_ids)
                    ids.append(move_ids[q])
                pair=[]
                for add in (False,True):
                    selection=tuple(ids if add else ids[:len(base)])
                    pay=gate
                    if add and more:
                        corrected=list(gate);corrected[3]=tuple(sorted(set(corrected[3])|{"Silvery Barbs"}));pay=tuple(corrected)
                    node=(c.t-1,c.ready,c.save_mod("con"),selection,pay)
                    if node not in shapes:shapes[node]=len(shapes)
                    pair.append(shapes[node])
                variants.append(tuple(pair))
            family[tuple(variants)]+=mass
        families[key]=family
    ordered=sorted(shapes,key=shapes.get)
    moves=[dict(zip(FIELDS,q)) for q in sorted(move_ids,key=move_ids.get)]
    material={"moves":moves,"shapes":ordered,"families":{k:list(v.items()) for k,v in families.items()}}
    evidence=WORK/"ward"/f"input-{lv}.json.gz"
    save(evidence,material);input_hash=hashlib.sha256(evidence.read_bytes()).hexdigest()
    latest=WORK/"ward"/f"level-{lv}.json.gz"
    if latest.is_file():
        old=packed(latest)
        if old.get("input")==input_hash and old.get("engine")==version and old.get("confirm")==[n,2*n]:return
    tables=[]
    for seed,screen,confirm in ((831127,128,n),(840300,256,2*n)):
        complete=[]
        for start in range(0,len(ordered),120):
            req={"moves":moves,"profiles":[dict(t=t,ready=r,con=c,options=ids,gate=g) for t,r,c,ids,g in ordered[start:start+120]],
                 "seed":seed,"screen":screen,"confirm":confirm}
            proc=subprocess.run(["node",str(script)],input=json.dumps(req,ensure_ascii=False).encode(),capture_output=True)
            if proc.returncode:raise RuntimeError((lv,proc.stderr.decode("utf8",errors="replace")[-1500:]))
            complete.extend(json.loads(proc.stdout))
        tables.append(complete)
    output=[]
    for k,weights in families.items():
        for rep,table in enumerate(tables):
            for scene in range(8):
                changes=[0.,0.];paid=[0.,0.]
                for options,mass in weights.items():
                    for side,metric in enumerate(("screen","defenseScreen")):
                        old=max((table[a][scene] for a,b in options),key=lambda r:r[metric])
                        new=max((table[b][scene] for a,b in options),key=lambda r:r[metric])
                        val,idx=("values",7) if side==0 else ("defense",0)
                        changes[side]+=mass*(new[val][idx]-old[val][idx])
                        policy=new["policy" if not side else "defensePolicy"]
                        if any(i>=0 and moves[i]["kind"]=="scc" for i in policy):paid[side]+=mass
                output.append((k,lv,rep,scene,*changes,*paid))
    save(latest,{"engine":version,"input":input_hash,"confirm":[n,2*n],"rows":output,"shapes":len(shapes),"moves":len(moves)})
    print("守闸",lv,len(shapes),len(output),flush=True)


def run(jobs=3,n=2048):
    script,rev=engine()
    scope=defaultdict(set)
    for r in read(HERE/"barbs-eligibility.csv.gz"):
        if float(r["原卡准备份额上界"])>0:scope[int(r["等级"])].add(r["身份"])
    tasks=[(lv,sorted(k),script,rev,n) for lv,k in sorted(scope.items())]
    if jobs==1:
        for task in tasks:level(task)
    else:
        with ProcessPoolExecutor(jobs) as pool:list(pool.map(level,tasks,chunksize=1))
    result=[];receipts=[]
    for lv,k,_,_,_ in tasks:
        data=packed(WORK/"ward"/f"level-{lv}.json.gz");assert data["engine"]==rev
        receipts.append((lv,data["shapes"],data["moves"],*data["confirm"],rev,data["input"],len(data["rows"])))
        for who,level_,rep,scene,x,y,a,b in data["rows"]:
            result.append((who,lv,rep,"分散" if scene//2%4>=2 else "集中","集火" if scene//2%2 else "齐射",int(scene%2),
                           x,y,a,b,0,0,0))
    write("barbs-ward-conditional.csv.gz",["身份","等级","确认组","站位","火力","预留动作与专注","射手可见60尺内综合交付差","近距独立防护差",
          "近距采用配置质量","近距防护采用配置质量","射手圈外差","全遮挡差","内部光耀差"],result)
    write("barbs-ward-receipts.csv",["等级","实测配置","干预数","确认甲","确认乙","执行SHA","原输入SHA","条件行数"],receipts)
    print("守闸条件对照",len(result),rev)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--workers",type=int,default=2);p.add_argument("--n",type=int,default=2048)
    a=p.parse_args();run(a.workers,a.n)
