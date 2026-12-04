"""Audit the single printed reconstruction spell against every actually prepared sheet."""
import argparse, hashlib, json, subprocess,sys
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from functools import cache
from pathlib import Path
from valda_selective import CORE,FULL,KEY,NEW,HERE,TMP,WORK,readobj,dump,digest,write,read
from valda_selective_scores import ward_source,reconstruction_ward_move

AUX=WORK/"reconstruction"
def freeze(x):
    if isinstance(x,dict):return tuple(sorted((k,freeze(v)) for k,v in x.items()))
    if isinstance(x,(list,tuple)):return tuple(map(freeze,x))
    return x

def scan():
    AUX.mkdir(exist_ok=True,parents=True)
    out={};rr=[]
    for lv in range(1,21):
        selected={}
        for group in ("production","shelves","book-amendments"):
            raw=readobj(TMP/group/f"level-{lv}.json.gz")
            prepared={i for i,p in enumerate(raw["profiles"]) if NEW in p["known"] and any(p["slots"])}
            for key,windows in raw["families"].items():
                if key in ("Ref",*CORE) or key.endswith(" [已付款本职]"):continue
                if group=="shelves" and key in selected and not key.startswith("base:@shelf/"):continue
                # Same fixed career weights at stock 0 before briefing. Long-
                # rest alternatives in the lawfully permitted shelf are not enough.
                draw=windows[0][0]
                mass=sum(wt for ids,wt in draw if any(i in prepared for i in ids))
                if any(any(i in prepared for i in ids) for stock in windows for draws in stock for ids,wt in draws) and not mass:
                    raise ValueError(("different prepared card at another site",lv,group,key))
                selected[key]={"group":group,"p":mass}
        out[str(lv)]={k:r for k,r in selected.items() if r["p"]>0}
        rr.extend((k,lv,r["group"],r["p"]) for k,r in out[str(lv)].items())
    dump(AUX/"prepared.json",out)
    write("valda-reconstruction-prepared.csv",["身份","等级","实测卡来源","已实际准备且有位的构筑概率"],rr)
    print(len(rr),"positive character levels",len({r[0] for r in rr}),"identities",flush=True)

def restored(level,keys):
    import legacy_checks as lc
    from characters import PublishedCard,WINDOWS,sourcespell_to_engine
    from casting_book import base_subject
    sourcespell_to_engine();lc.cache_subclass()
    from book_parents import register
    register()
    results={}
    for group,who in keys.items():
        path=TMP/group/"legacy-in"/f"level-{level}.json.gz";original=readobj(path)
        base=original["req"];moves=base["moves"].copy();moves_by={freeze(m):i for i,m in enumerate(moves)}
        schemas={};profiles=[];families={};mass={};ia={}
        def signature(p):
            return (p["t"],bool(p["ready"]),p["con"],tuple(sorted(p["options"])),freeze(p["gate"]))
        def stored(p):
            sign=signature(p)
            if sign not in schemas:schemas[sign]=len(profiles);profiles.append(p)
            return schemas[sign]
        for k,prob in who.items():
            if k==FULL:continue
            src=k.removesuffix(" [关联出版物]");linked=k!=src;weights=Counter();oldMass=Counter();newMass=0.
            for share,c in lc.counterfactual(src,level,linked):
                for w in WINDOWS:
                    a=replace(c,window=w);weight=share/len(WINDOWS)
                    old,gate,sg=lc.fieldpack(a)
                    # Reconstruct the *same original* option IDs, including any
                    # stored gate/drop policy; never import by class name alone.
                    indices=[]
                    for action in old:
                        typed=dict(zip(lc.FIELDS,action))
                        pos=moves_by.get(freeze(typed))
                        if pos is None:raise ValueError(("unmatched original move",level,k,typed))
                        indices.append(pos)
                    row=dict(t=a.t-1,ready=a.ready,con=a.save_mod("con"),options=sorted(indices),gate=gate)
                    oldMass[signature(row)]+=weight
                    extra=reconstruction_ward_move(a)
                    if extra:
                        move=dict(zip(lc.FIELDS,extra));mk=freeze(move)
                        if mk not in moves_by:moves_by[mk]=len(moves);moves.append(move)
                        gr=tuple(sorted(set((*old,extra))))
                        row={**row,"options":sorted([*indices,moves_by[mk]]),"gate":tuple(lc.return_gate(a,gr))}
                        newMass+=weight
                    weights[stored(row)]+=weight
            archived=Counter()
            for ix,q in original["families"][k].items():archived[signature(base["profiles"][int(ix)])]+=q
            if set(archived)!=set(oldMass) or any(abs(q-oldMass[sg])>1e-8 for sg,q in archived.items()):
                raise ValueError(("original battle profile does not reproduce. Preserve receipt before rerunning",level,group,k,len(archived),len(oldMass)))
            if abs(newMass-prob)>1e-8:raise ValueError(("prepared share disagrees",level,group,k,newMass,prob))
            families[k]=dict(weights);mass[k]=newMass
        if not families:continue
        packet={**base,"moves":moves,"profiles":profiles}
        result=subprocess.run(["node",str(WORK/"controlled-engine/ward_rolls.mjs")],input=json.dumps(packet).encode(),capture_output=True)
        if result.returncode:raise ValueError(result.stderr.decode("utf8",errors="replace")[-1500:])
        raw=json.loads(result.stdout);assert len(raw)==len(profiles)
        for k,dist in families.items():
            values=[[sum(w*raw[i][scene][f][j] for i,w in dist.items()) for f,j in (("values",7),("defense",0))] for scene in range(16)]
            results[k]={"ward":values,"p":mass[k],"group":group,"priorfile":digest(path),"forms":len(dist)}
        dump(AUX/"requests"/(group+f"-{level}.json.gz"),{"moves":moves,"profiles":profiles,"families":families,"seed":packet["seed"],"screen":packet["screen"],"confirm":packet["confirm"]})
    return results

def one(lv):
    by=readobj(AUX/"prepared.json")[str(lv)]; groups=defaultdict(dict)
    for k,v in by.items():groups[v["group"]][k]=v["p"]
    result=restored(lv,groups) if by else {}
    if FULL in by:
        src=WORK/"controlled/full/legacy"/f"level-{lv}.json.gz"
        result[FULL]={"ward":readobj(src)[FULL]["ward"],"p":by[FULL]["p"],"group":"production","priorfile":digest(src),"forms":len(readobj(WORK/"controlled/full/legacy-in"/f"level-{lv}.json.gz")["families"][FULL])}
    assert set(result)==set(by)
    dump(AUX/"levels"/f"level-{lv}.json.gz",result)
    print(lv,len(result),flush=True)

def run(jobs,levels):
    ward_source()
    def worker(l):
        p=subprocess.run([sys.executable,"-B","-X","utf8",str(Path(__file__).resolve()),"one","--levels",str(l)],capture_output=True)
        if p.returncode:raise RuntimeError((l,p.stderr.decode("utf8",errors="replace")[-2300:]))
    with ThreadPoolExecutor(max_workers=jobs) as pool:list(pool.map(worker,levels))

def export():
    vals=[];changed=[];bundle={};check=Counter()
    for lv in range(1,21):
        level=str(lv);refs={};record=readobj(AUX/"levels"/f"level-{lv}.json.gz");bundle[level]={}
        for k,r in sorted(record.items()):
            g=r["group"]
            if g not in refs:refs[g]=readobj(TMP/g/"legacy"/f"level-{lv}.json.gz")
            prev=refs[g][k]["ward"];new=r["ward"];assert len(prev)==len(new)==16
            anymove=False
            for scene,(old,updated) in enumerate(zip(prev,new,strict=True)):
                assert len(old)==len(updated)==2
                div=[b-a for a,b in zip(old,updated)]
                assert all(0-1e-12<=v<=1.00000000001 for v in updated)
                anymove|=any(abs(d)>1e-10 for d in div)
                vals.append((k,lv,g,r["p"],scene,scene//2,scene%2,*old,*updated,*div,r["forms"],r["priorfile"]))
            bundle[level][k]=new
            check["有效准备身份等级"]+=1;check["实际改变身份等级"]+=int(anymove)
            changed.append((k,lv,g,r["p"],anymove,r["forms"],r["priorfile"]))
    write("valda-reconstruction-ward-cells.csv.gz",["身份","等级","来源","实备份额","十六窗口序号","基础危害编号","锁岗","原岗位效益","原防护见证","新岗位效益","新防护见证","岗位效益差","防护见证差","加权形态数","原测指纹"],vals)
    write("valda-reconstruction-ward-levels.csv",["身份","等级","来源","实备份额","实际改变","加权形态数","原测指纹"],changed)
    dump(HERE/"valda-reconstruction-ward.json.gz",bundle)
    print(len(changed),"signed level rows",len(vals),"paired cells",dict(check),flush=True)


def check():
    source=readobj(AUX/"prepared.json");ward=readobj(HERE/"valda-reconstruction-ward.json.gz")
    cells=list(read(HERE/"valda-reconstruction-ward-cells.csv.gz"))
    seen=set();diffs=Counter()
    for level,rows in source.items():assert set(rows)==set(ward[level])
    for a in cells:
        l,k,j=a["等级"],a["身份"],int(a["十六窗口序号"])
        assert (l,k,j) not in seen;seen.add((l,k,j))
        entry=ward[l][k][j]
        assert abs(float(a["实备份额"])-source[l][k]["p"])<1e-9
        assert all(abs(v-float(a[name]))<1e-10 for v,name in zip(entry,["新岗位效益","新防护见证"]))
        for old,new,d in [("原岗位效益","新岗位效益","岗位效益差"),("原防护见证","新防护见证","防护见证差")]:
            assert abs(float(a[new])-float(a[old])-float(a[d]))<1e-10
        if any(abs(float(a[name]))>1e-10 for name in ("岗位效益差","防护见证差")):diffs[l,k]+=1
    alllevels=sum(len(rows) for rows in ward.values());assert len(seen)==alllevels*16
    valid=[("实备原表与导出等级键完全一致",alllevels),("旧新场地值与差额逐个一致",len(seen)),
           ("出现实际变化的身份等级",len(diffs)),("出现实际变化的独立场地",sum(diffs.values()))]
    write("valda-reconstruction-checks.csv",["验证","数量"],valid)
    print(valid,flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("step",choices=["scan","one","run","export","check"]);p.add_argument("--jobs",type=int,default=7);p.add_argument("--levels",nargs="+",type=int,default=list(range(1,21)));a=p.parse_args()
    if a.step=="one":one(a.levels[0])
    elif a.step=="scan":scan()
    elif a.step=="run":run(a.jobs,a.levels)
    elif a.step=="check":check()
    else:export()
