"""A jointly executed alternative inventory, including the party's SCC regime."""
import gzip
import hashlib
import json
from pathlib import Path
from .arcana import THEURGY
from .core import *
from .replay import packet,execute,_control_result
from .rules import BANNERS
from .store import FunctionStore,ReplayRequired
from strength.storage import atomic_bytes


def joint(store,key,lv,opt,env="standard"):
    from .heliana import TARGETS as HEL
    from .missiles import TARGETS as MM
    from .steel import KEY as SMITH
    from .harvest_patch import HARVEST
    if not store.shared_current_budget(key,lv):
        raise ReplayRequired({"identity":key,"missing":"this adapter is for a funded Warlord publication arm"})
    skills=opt["custom"]
    read_skills={"Arcana","Perception","Medicine","Survival","Insight","Nature","Persuasion","Intimidation","Athletics","Stealth","Investigation"}
    if any(r["type"]!="trained_skill" or r["skill"] not in read_skills or r.get("payment",{}).get("type")!="replace_skill" or
           r["payment"].get("skill") not in read_skills or set(r["eligible_classes"])!={"Warlord"} for r in skills):
        raise ReplayRequired({"missing":"changed spell, ordinary writing Dexterity/Deception, lock work, save, or other special probe needs its own joint trial"})
    if env!="standard" or opt["carry"] or opt["rest"]:
        raise ReplayRequired({"missing":"inseparable ordered days require their own joint score vector"})
    co=store._cohort(key,lv);t=tier(lv)
    previous_days,previous_fields,previous_ctl=store._data(co,key,lv,env,int(key==SMITH and opt['scc']=='off'))
    first=5*(t-1)
    official=key==SMITH
    label,request=packet(store,key,lv,env,"mixed",opt,task=f"day.{first}",samples=2048 if official else 512,screen=160 if official else 48,trace_samples=0)
    jobs=[];labels=[]
    for di,team,j in sorted(previous_days):
        jobs.append({"kind":"day","task":di,"days":[di],"team":("mixed","bard")[team],"seed":(870251,1208749 if official else 431887)[j],
                     "train":(290117,290117 if official else 913991)[j],"policies":[0,1,2,3],"seats":["candidate","reference"]})
        labels.append(("day",di,team,j))
    for i,b,locked in sorted(previous_fields):
        for j,s in enumerate((1512201,8804107)):
            jobs.append({"kind":"field","task":i,"branch":b,"locked":bool(locked),"seed":s,"train":492713,
                         "policies":[2,0,1] if i<3 else [0],"seats":["candidate","reference","bard"]})
            if official:jobs[-1]['screen']=128
            labels.append(("field",i,b,locked,j))
    request["jobs"]=jobs
    from .kernel import materialize
    kernel=materialize(store,label).name
    signature=hashlib.sha256(packed([kernel,request]).encode()).hexdigest()
    path=ROOT/"tmp/strength-vectors/function-variants"/(signature+".json.gz")
    if path.is_file():
        ledger=json.loads(gzip.decompress(path.read_bytes()))
        if ledger["sha256"]!=hashlib.sha256(packed(ledger["outcomes"]).encode()).hexdigest():
            raise ValueError(("corrupt alternative encounter confirmation",path))
        measurements=ledger["outcomes"]
    else:
        measurements=execute(store,(label,request))
        ledger={"rules":kernel,"input":signature,"sha256":hashlib.sha256(packed(measurements).encode()).hexdigest(),"outcomes":measurements}
        path.parent.mkdir(parents=True,exist_ok=True);atomic_bytes(path,gzip.compress(packed(ledger).encode(),mtime=0))
    days={k:dict(v) for k,v in previous_days.items()};field={k:dict(v) for k,v in previous_fields.items()}
    reference_fields={seat:{k:dict(v) for k,v in previous_fields.items()} for seat in ("reference","bard")}
    reference_days={k:dict(v) for k,v in store._data(co,REF,lv,env,0)[0].items()}
    for coords,out in zip(labels,measurements,strict=True):
        result=out["seats"]["candidate"]
        if coords[0]=="day":
            row=days[coords[1:]];means=result["mean"];ref=out["seats"]["reference"]["mean"]
            for k,v in zip(("success","combat","civil","primary_rate","secondary_rate","both_rate","rests","spent"),means[:8],strict=True):row[k]=v
            row.update(margin=100*(means[0]-ref[0]),policy=result["policy"],source="joint:"+signature)
            target=reference_days[coords[1:]]
            for k,v in zip(("success","combat","civil","primary_rate","secondary_rate","both_rate","rests","spent"),ref[:8],strict=True):target[k]=v
            target.update(margin=0.,policy=out["seats"]["reference"]["policy"],source="joint:"+signature)
        else:
            row=field[coords[1:-1]];row[("a","b")[coords[-1]]]=result["mean"][0];row["source"]="joint:"+signature
            for seat,fields in reference_fields.items():
                r=fields[coords[1:-1]];value=out["seats"][seat]
                r[("a","b")[coords[-1]]]=value["mean"][0];r.update(source="joint:"+signature,policy=value["policy"])
    if opt["custom"] or opt["range"]!=60:
        if key in (THEURGY,SMITH,HARVEST,*HEL,*MM):raise ReplayRequired({"identity":key,"missing":"joint printed mechanics, custom training and modified reaction geometry"})
        from .typed_control import measure
        q=measure(co,key,lv,opt,"after")
    elif key==HARVEST and store.harvest_current:
        from .store import unpack
        if opt["scc"]=="off":
            proof=store.current.execute('SELECT source,observations FROM harvest_off WHERE lv=?',(lv,)).fetchone()
            if not proof:raise ReplayRequired({"identity":key,"level":lv,"missing":"jointly prepared and SCC-disabled independent cases"})
            seats=unpack(proof['observations'])
        else:seats={k:store._data(co,k,lv,env,2 if k==key else 0)[2] for k in (key,REF,"Bard")}
        q={"panel":[seats[k]['panel'] for k in (key,REF,"Bard")],"transport":[seats[key]['civil'][2:]]}
    else:q=_control_result(co,key,lv,opt["scc"],tuple(sorted(opt["flags"])))
    if key==THEURGY:
        import subprocess,sys
        p=subprocess.run([sys.executable,"-B","-m","strength.function.arcana_control",str(store.root),str(lv),"--panel",opt["scc"]],
                         cwd=ROOT,capture_output=True)
        if p.returncode:raise ReplayRequired({"identity":key,"level":lv,"missing":"current shared-channel panel","cause":p.stderr.decode(errors="replace")[-1000:]})
        x,t=json.loads(p.stdout.splitlines()[-1])
        q={"panel":[x,*q["panel"][1:]],"transport":[t,*q["transport"][1:]]}
    extra=None
    if key==HARVEST and store.harvest_current:
        extra={**{x:seats[key][x] for x in ("ward","alarm","joint")},"seal":seats[key]['civil'][:2]}
    if key in (*HEL,*MM):
        import subprocess,sys
        p=subprocess.run([sys.executable,"-B","-m","strength.function.heliana_control",str(store.root),"--keys",key,"--levels",str(lv),"--panel",opt["scc"]],
                         cwd=ROOT,capture_output=True)
        if p.returncode:raise ReplayRequired({"identity":key,"level":lv,"missing":"current school or cuisine functional cases","cause":p.stderr.decode(errors="replace")[-1100:]})
        rec=json.loads(p.stdout.splitlines()[-1]);extra=rec["special"]
        q={"panel":[rec["panel"],*q["panel"][1:]],"transport":[rec["transport"],*q["transport"][1:]]}
    if key==SMITH:
        import subprocess,sys
        p=subprocess.run([sys.executable,'-B','-m','strength.function.steel_control',str(store.root),'--levels',str(lv),'--panel',opt['scc']],cwd=ROOT,capture_output=True)
        if p.returncode:raise ReplayRequired({'identity':key,'level':lv,'missing':'EFA controlled joint under the actual intervention','cause':p.stderr.decode(errors='replace')[-1000:]})
        rec=json.loads(p.stdout.splitlines()[-1]);extra=rec['special']
        q={"panel":[rec['panel'],*q['panel'][1:]],"transport":[rec['transport']]}
    ctl={**previous_ctl,"source":"joint:"+signature,"panel":q["panel"][0],"panel_ref":q["panel"][1],"panel_bard":q["panel"][2],
         "civil":[*previous_ctl["civil"][:2],*q["transport"][0]],"mode":3}
    if extra:
        ctl.update(ward=extra["ward"],alarm=extra["alarm"],joint=extra["joint"],civil=[*extra["seal"],*q["transport"][0]])
    return (days,field,ctl),reference_fields,reference_days,ledger["sha256"]


class VariantStore(FunctionStore):
    def __init__(self,source,key,lv,opt):
        super().__init__(source.root)
        self.candidate=key;self.level=lv;self.options=opt;self.origin=source;self.other_current={}
        self.material,self.reference_fields,self.reference_days,self.receipt=joint(source,key,lv,opt)
    def _mode(self,rules):return 3
    def _data(self,co,name,lv,env,mode):
        if mode==3:
            candidate_co=self.origin._cohort(self.candidate,self.level)
            if co==candidate_co and name==self.candidate and lv==self.level and env=="standard":return self.material
            if co==self.origin._cohort(name,lv) and env=="standard" and self.shared_current_budget(name,lv):
                if (name,lv) not in self.other_current:self.other_current[name,lv]=joint(self.origin,name,lv,self.options)[0]
                return self.other_current[name,lv]
            if co==candidate_co and name in (REF,FIXED,"Bard") and lv==self.level and env=="standard":
                orig=super()._data(co,name,lv,env,int(self.options["scc"]=="off"))
                return self.reference_days if name==REF else orig[0],self.reference_fields["reference" if name==REF else "bard"],orig[2]
            # Controlled references in the candidate's arm are returned above;
            # central field/day peers use the already confirmed matching SCC arm.
            return super()._data(co,name,lv,env,int(self.options["scc"]=="off"))
        return super()._data(co,name,lv,env,mode)
    def close(self):
        self._raw.cache_clear();FunctionStore._data.cache_clear();self._cohort.cache_clear();self._parent.cache_clear()
        self.meta.close()
        if self.current:self.current.close()
        for s in self.shards.values():s.close()
