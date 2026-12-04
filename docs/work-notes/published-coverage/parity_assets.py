"""Selected target facts and bounded, legal Shapechange attack forms from the shared DPR source."""
import json,re
from pathlib import Path
from library import HERE,ROOT,TMP,DATA,load,read,write,write_bytes
from books import archive
from dpr.resource_matrix.subclasses.transformation import moves,keep,monsters,cr

def verified_targets(world):
    bysource={}
    partner=archive()[0];out={};record=[]
    for key,m in world["monsters"].items():
        src=m["source"];name=m.get("printed",key.rsplit("/",1)[-1])
        if src not in bysource:
            f=DATA/"bestiary"/("bestiary-"+src.lower()+".json")
            rows=load(f).get("monster",[]) if f.is_file() else []
            if not rows:rows=[r for (kind,*_),(r,p) in partner.get(src,{}).items() if kind=="monster"]
            bysource[src]={r["name"]:r for r in rows}
        r=bysource[src].get(name)
        if not r:continue
        ty=r.get("type",m["type"]);tags=ty.get("tags",[]) if isinstance(ty,dict) else []
        value={"int":r.get("int"),"type":m["type"],"size":r.get("size",[]),"condition":m.get("condition",[]),"tags":[x for x in tags if isinstance(x,str)]}
        out[key]=value
        if name not in out:out[name]=value
        record.append((key,src,name,value["int"],str(value["size"])))
    return out,record

def printed_forms():
    choices=("Riding Horse","Mammoth","Giant Ape","Fire Giant","Cloud Giant","Young Blue Dragon","Adult Gold Dragon","Planetar","Pit Fiend","Marilith","Goristro","Balor")
    forms={}
    for name in choices:
        r=monsters()[name];ac=r["ac"][0];mobile={k:(v.get('number',0) if isinstance(v,dict) else v) for k,v in r["speed"].items() if k in ('walk','fly','swim','climb')}
        row={"name":name,"source":r['source'],"cr":float(cr(r)),"maxHP":r['hp']['average'],"ac":ac.get('ac') if isinstance(ac,dict) else ac,
             "speed":mobile,"physical":[r[n] for n in ('str','dex','con')],"resist":[k for k in r.get("resist",[]) if isinstance(k,str)],
             "immune":[k for k in r.get("immune",[]) if isinstance(k,str)],"moves":[]}
        for lane in ("close_sustained","ranged_sustained","ranged_aoe"):
            for m in moves(lane):
                if m.monster!=name or not keep(m,"Shapechange",20) or not m.action or m.own_spell:continue
                actions=[]
                for event in m.action:
                    wanted=[(n,d) for n,d,_ in event.get('dice',[])]
                    for printed in r.get('action',[]):
                        line=str(printed.get('entries',[]))
                        matches=re.findall(r'\{@damage (\d+)d(\d+)(?:\s*[+-]\s*\d+)?\}\)\s*(acid|bludgeoning|cold|fire|force|lightning|necrotic|piercing|poison|psychic|radiant|slashing|thunder)\s+damage',line,re.I)
                        if wanted and wanted==[(int(n),int(d)) for n,d,ty in matches[:len(wanted)]]:
                            actions.append({**event,'types':[ty.lower() for _,_,ty in matches[:len(wanted)]],'printed':printed['name']});break
                    else:break
                if len(actions)!=len(m.action):continue
                move=dict(title=m.title,reach=m.reach,action=actions,recharge=float(m.recharge),lane=lane)
                if not any(move["reach"]==u["reach"] and move["action"]==u["action"] for u in row["moves"]):row["moves"].append(move)
        if row["moves"]:forms[name]=row
    return forms

def run():
    from prepare import readzip
    out,record=verified_targets(readzip(TMP/"production/world.json.gz"));forms=printed_forms()
    write_bytes(HERE/"parity-targets.json",json.dumps(out,sort_keys=True,separators=(",",":")).encode())
    write("parity-target-facts.csv",["场内键","数据源","生物","智力值","体型"],record)
    write_bytes(HERE/"parity-forms.json",json.dumps(forms,sort_keys=True,separators=(",",":")).encode())
    print(len(record),"local stat blocks;",len(forms),"witnessable form stat blocks")
if __name__=="__main__":run()
