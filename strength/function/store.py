"""Read numerical observations and compose their explicitly priced, matched-seat task terms."""
from __future__ import annotations
from collections import Counter
from contextlib import closing
from functools import lru_cache
import json
import math
from pathlib import Path
import sqlite3
import zlib
from .core import *


def connection(path):
    cx=sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True)
    cx.execute("PRAGMA query_only=ON")
    cx.row_factory=sqlite3.Row
    return cx


def unpack(raw):
    return None if raw is None else json.loads(zlib.decompress(raw))


class ReplayRequired(LookupError):
    """A genuinely interacting variant needs a joint replay before it can be scored."""


class FunctionStore:
    def __init__(self,output_dir):
        self.root=Path(output_dir)
        self.meta=connection(self.root/"function.sqlite3")
        from .scene_revision import VERSION
        self.scene_revision=bool(self.meta.execute("SELECT 1 FROM evidence WHERE name=?", (VERSION,)).fetchone())
        from .route_revision import VERSION as ROUTES
        self.route_revision=bool(self.meta.execute("SELECT 1 FROM evidence WHERE name=?", (ROUTES,)).fetchone())
        if all((self.root/f"function-l{lv:02}.sqlite3").is_file() for lv in range(1,21)):
            from .partition import union
            self.shards={t:union(self.root,t) for t in range(1,5)}
        else:self.shards={t:connection(self.root/f"function-t{t}.sqlite3") for t in range(1,5)}
        self.names={r["name"]:dict(r) for r in self.meta.execute("SELECT * FROM actor")}
        self._auditor_names={v["id"]:k for k,v in self.names.items()}
        self.envs={r["name"]:r["id"] for r in self.meta.execute("SELECT * FROM env")}
        self.dread_current=bool(self.meta.execute("SELECT 1 FROM evidence WHERE name='dread-mobility-602'").fetchone())
        self.preferences={r["term"]:dict(r) for r in self.meta.execute("SELECT * FROM preference")}
        self.prompts={(r["kind"],r["idx"],r["branch"],r["tier"]):dict(r) for r in self.meta.execute("SELECT * FROM proposition")}
        self.current=connection(self.root/"function-current.sqlite3") if (self.root/"function-current.sqlite3").is_file() else None
        self.harvest_current=bool(self.current and self.current.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='harvest_choice'").fetchone())
        self.paid_grants_current=bool(self.current and self.current.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='grant_revision'").fetchone())
    def __enter__(self):return self
    def __exit__(self,*exc):self.close()
    def close(self):
        self._raw.cache_clear();self._data.cache_clear();self._cohort.cache_clear();self._parent.cache_clear()
        self.meta.close()
        if self.current:self.current.close()
        for db in self.shards.values():db.close()
    def _person(self,name,lv):
        r=self.names[name]
        if not 1<=lv<=r["cap"]:raise ValueError(("outside published character levels",name,lv,r["cap"]))
        return r
    def _shelf(self,name,shelf):
        if shelf in (None,"same","standard"):return name
        if shelf in ("related","linked"):
            k=name if name.endswith(LINKED) else name+LINKED
            if k not in self.names:raise KeyError(("no such related-book seat",name))
            return k
        raise ValueError(("unknown publication shelf",shelf))
    def shared_current_budget(self,identity,level):
        from .arcana import THEURGY
        from .missiles import TARGETS as MM
        from .heliana import TARGETS as HEL
        from .steel import KEY as SMITH
        from .harvest_patch import HARVEST
        return (self.harvest_current and identity==HARVEST and level>=5 or identity in (THEURGY,SMITH,*MM,*HEL) and level>=3 or
                self.names[identity]["class_name"]=="Warlord" and level>=5 and identity.removesuffix(LINKED).endswith("/KT-CLL"))
    def _joint_off(self,identity,level):
        from .replay import options,envelope
        from .rules import BANNERS,SCC
        from .variant import VariantStore
        opt=options(envelope({"resources":[{"op":"ban","id":SCC}]}))
        if self.names[identity]["class_name"]=="Warlord":opt.update(flags=set(BANNERS),before_flags=set(BANNERS))
        return VariantStore(self,identity,level,opt)
    @lru_cache(maxsize=16000)
    def _cohort(self,name,lv):
        who=self._person(name,lv)
        if who["official"]:return 0
        db=self.shards[tier(lv)]
        for c in (1,2,3):
            if db.execute("SELECT 1 FROM day WHERE cohort=? AND actor=? AND lv=? LIMIT 1",(c,who["id"],lv)).fetchone():return c
        raise LookupError(("no measured cohorts",name,lv))
    def _region(self,name,lv):
        target=self.meta.execute("SELECT e.name,r.p FROM region r JOIN env e ON e.id=r.env WHERE r.actor=? AND r.lv=?",
                                 (self.names[name]["id"],lv)).fetchone()
        return tuple(target) if target else ("standard",0.)
    def counterfactual_file(self,level):
        for name in ("function-counterfactual.sqlite3","function-counterfactual-partial.sqlite3"):
            file=self.root/name
            if file.is_file():
                with closing(connection(file)) as cf:
                    if cf.execute("SELECT 1 FROM source WHERE lv=?",(level,)).fetchone():return file
        return None
    @lru_cache(maxsize=2000)
    def _parent(self,identity,level,co):
        from .parents import pair
        return pair(self,identity,level,co)
    def proposition(self,kind,index,branch,tier):
        return dict(self.prompts[kind,index,branch,tier])
    def _label(self,key,t):
        parts=key.split(".");i=int(parts[1])
        if parts[0]=="day":return self.prompts.get(("day",i,0,t),{}).get("prompt",key)
        if parts[0] in ("field","control"):
            j=int(parts[2]);kind="field" if parts[0]=="field" else "controlled"
            parent=(FIELDS if kind=="field" else AXES)[i]
            prompt=self.prompts.get((kind,i,j,t),{}).get("prompt","")
            return parent+" · "+prompt if prompt else parent+f"／第{j+1}题"
        if parts[0]=="ward":return "五轮守闸 · "+("箭阵","光耀")[i//4]+"／"+("集中","分散")[i//2%2]+"／"+("齐射","集火")[i%2]
        if parts[0]=="alarm":return ("三人先攻","三人豁免","指定一人豁免")[i//8]+" · "+("集中","分散")[(i%8)//4]+"／"+("可主动支援" if i%4==0 else "只计被动来源")
        return ("普通验签","严格验签","明亮走廊签收","昏暗走廊签收","远地无树中继","远地有树中继")[i]
    def _mode(self,rules):
        if not rules:return 0
        if rules=="current" or isinstance(rules,dict) and rules.get("edition")=="current" and not set(rules)-{"edition"}:return 2
        from .replay import envelope
        from .rules import SCC
        specification=envelope(rules)
        if specification["policy"] or specification["scenes"] or any(r["id"]!=SCC or r["op"]!="ban" for r in specification["resources"]):
            raise ReplayRequired({"requested":rules,"reason":"this combination needs a joint execution on the fixed cards"})
        return int(bool(specification["resources"]))
    @lru_cache(maxsize=512)
    def _data(self,cohort,name,lv,env,mode):
        if mode==2:
            base_days,base_fields,base_ctl=self._data(cohort,name,lv,env,0)
            from .steel import KEY as SMITH
            affected=self.shared_current_budget(name,lv) and cohort==(0 if name==SMITH else 1)
            if not affected:return base_days,base_fields,base_ctl
            if self.current is None:raise ReplayRequired({"identity":name,"level":lv,"reason":"current joint score inputs have not been published"})
            if env!="standard":raise ReplayRequired({"reason":"no funded Warlord setting environment","environment":env})
            scope=self.current.execute("SELECT source,panel,civil FROM accepted WHERE who=? AND lv=?",(name,lv)).fetchone()
            if not scope:raise ReplayRequired({"identity":name,"level":lv,"reason":"current observations have not been certified"})
            days={k:dict(v) for k,v in base_days.items()};fields={k:dict(v) for k,v in base_fields.items()}
            for x in self.current.execute("SELECT * FROM day_result WHERE who=? AND lv=?",(name,lv)):
                code=x["di"],x["team"],x["rep"];r=days[code];m=json.loads(x["metrics"])
                ref=r["success"]-r["margin"]/100
                for k,v in zip(("success","combat","civil","primary_rate","secondary_rate","both_rate"),m[:6],strict=True):r[k]=v
                r.update(margin=100*(m[0]-ref),rests=m[6],spent=m[7],policy=x["policy"],source=scope["source"])
            for x in self.current.execute("SELECT * FROM field_result WHERE who=? AND lv=?",(name,lv)):
                r=fields[x["job"],x["branch"],x["locked"]];r.update(a=x["a"],b=x["b"],policy=x["policy"],source=scope["source"])
            ct=dict(base_ctl);ct["panel"]=unpack(scope["panel"]);ct["civil"]=unpack(scope["civil"]);ct.update(mode=2,source=scope["source"])
            if scope["source"] in (900003,900004,900005,900006,900007):
                extra=self.current.execute("SELECT ward,alarm,joint FROM additional WHERE who=? AND lv=?",(name,lv)).fetchone()
                if not extra:raise ReplayRequired({"identity":name,"level":lv,"missing":"joint special supporting tests"})
                ct.update({field:unpack(extra[field]) for field in ("ward","alarm","joint")})
            return days,fields,ct
        db=self.shards[tier(lv)];aid=self.names[name]["id"];eid=self.envs[env]
        days={};field={}
        for r in db.execute("SELECT * FROM day WHERE cohort=? AND actor=? AND lv=? AND env=? AND mode IN (0,?) ORDER BY mode",
                            (cohort,aid,lv,eid,mode)):
            days[r["di"],r["team"],r["rep"]]=dict(r)
        for r in db.execute("SELECT * FROM field WHERE cohort=? AND actor=? AND lv=? AND env=? AND mode IN (0,?) ORDER BY mode",
                            (cohort,aid,lv,eid,mode)):
            field[r["job"],r["branch"],r["locked"]]=dict(r)
        if mode:
            kinds={r[0] for r in db.execute("SELECT kind FROM coverage WHERE cohort=? AND actor=? AND lv=? AND env=? AND mode=?",(cohort,aid,lv,eid,mode))}
            if not {"day","field"}<=kinds:raise ReplayRequired({"identity":name,"level":lv,"environment":env,"missing":sorted({"day","field"}-kinds)})
        ctl=db.execute("SELECT * FROM controlled WHERE cohort=? AND actor=? AND lv=? AND mode IN (0,?) ORDER BY mode DESC LIMIT 1",(cohort,aid,lv,mode)).fetchone()
        if not ctl and cohort==3:ctl=db.execute("SELECT * FROM controlled WHERE cohort=1 AND actor=? AND lv=? AND mode=0",(aid,lv)).fetchone()
        values={k:unpack(ctl[k]) for k in ("panel","panel_ref","panel_bard","ward","alarm","civil","joint")} if ctl else {}
        if ctl:values.update(source=ctl["source"],mode=ctl["mode"])
        if ctl and mode==1 and ctl["mode"]==0:
            file=self.counterfactual_file(lv)
            if file:
                with closing(connection(file)) as cf:
                    entry=cf.execute("SELECT subject,ordinary,fixed,witness FROM panel WHERE study='scc-off' AND who=? AND lv=? AND cohort=?",(name,lv,cohort)).fetchone()
                if entry:
                    values.update(panel=unpack(entry[0]),panel_ref=unpack(entry[1]),panel_bard=unpack(entry[2]),mode=1,control_proof=json.loads(entry[3]))
        return days,field,values
    def observations(self,identity,level,environment="standard",team=None,*,rules=None,cohort=None):
        if self._mode(rules)==1 and self.shared_current_budget(identity,level):
            with self._joint_off(identity,level) as v:return v.observations(identity,level,environment,team)
        co=self._cohort(identity,level) if cohort is None else cohort
        if environment=="setting":environment=self._region(identity,level)[0]
        mode=self._mode(rules);days,fields,controlled=self._data(co,identity,level,environment,mode)
        teams=set(SEATS.values()) if team is None else {SEATS[team]}
        return {"days":[dict(v) for (_,s,_),v in days.items() if s in teams],"fields":[dict(v) for v in fields.values()],
                "controlled":controlled,"evidence_ids":sorted({v["source"] for v in [*days.values(),*fields.values()]}|({controlled["source"]} if controlled else set()))}
    def controlled_rates(self,identity,level,*,shelf=None,edition="current",rules=None):
        identity=self._shelf(identity,shelf);co=self._cohort(identity,level)
        mode=self._mode(rules or ({"edition":"current"} if edition=="current" else None))
        if mode==1 and self.shared_current_budget(identity,level):
            with self._joint_off(identity,level) as v:return v.controlled_rates(identity,level)
        _,_,c=self._data(co,identity,level,"standard",mode)
        _,_,b=self._data(co,REF,level,"standard",mode)
        _,_,partner=self._data(co,FIXED if co==0 else "Bard",level,"standard",mode)
        arrays=c["panel"],c["panel_ref"] or b["panel"],c["panel_bard"] or partner["panel"]
        if mode==1 and c["mode"]!=mode:
            from .replay import controlled_panel
            arrays=controlled_panel(self,co,identity,level,*arrays,mode)
        result=[]
        for i,axis in enumerate(AXES):
            a,r,h=(math.fsum(w*v for w,v in zip(CASE_W,p[i],strict=True)) for p in arrays)
            result.append({"axis":axis,"axis_id":i,"subject":a,"ordinary":r,"fixed_bard":h,
                           "gap_filled":None if r>=1 else (a-r)/(1-r),"unit":"delivery_fraction",
                           "cases":[{"label":self._label(f"control.{i}.{j}",tier(level)),"weight":w,"subject":arrays[0][i][j],
                                     "ordinary":arrays[1][i][j],"fixed_bard":arrays[2][i][j]} for j,w in enumerate(CASE_W)]})
        return {"identity":identity,"level":level,"edition":edition,"rows":result}
    @lru_cache(maxsize=768)
    def _raw(self,co,name,lv,env,team,mode):
        ds,fs,ct=self._data(co,name,lv,env,mode)
        _,rf,rc=self._data(co,REF,lv,env,mode)
        _,bf,bc=self._data(co,FIXED,lv,env,mode)
        if not bf:_,bf,bc=self._data(co,"Bard",lv,env,mode)
        if not bc:_,_,bc=self._data(co,"Bard",lv,env,mode)
        # The original expanded controlled questions measured the candidate
        # Bard, while the independent field uses its fixed replacement seat.
        if co!=0:
            _,_,controlled_bard=self._data(co,"Bard",lv,env,mode)
            if controlled_bard:bc=controlled_bard
        if not ds or not fs or not ct:raise LookupError(("incomplete task sources",co,name,lv,env,bool(ds),bool(fs),bool(ct)))
        result={}
        def put(term,value,evidence):
            pref=self.preferences[term]
            result[term]={"term_id":term,"label":self._label(term,tier(lv)),"group":pref["channel"],"module":pref["module"],"unit":"seat_pp",
                          "raw_seat_pp":value,"default_weight":pref["weight"],"evidence":evidence}
        t=tier(lv)
        for di in range(5*(t-1),5*t):
            a,b=(ds[di,team,j] for j in (0,1))
            put(f"day.{di}",(a["margin"]+b["margin"])/2,
                {"source_ids":[a["source"],b["source"]],"joint_execution":["day",co,name,lv,env,di,team,mode],
                 "operator":"whole_party","comparator":"same four-seat shell with ordinary replacement"})
        for j in range(17):
            for branch in range(2):
                key=(j,branch,0);x,b,h=fs[key],rf[key],bf[key]
                put(f"field.{j}.{branch}",sampled_seat((x["a"],x["b"]),(b["a"],b["b"]),(h["a"],h["b"]),team),
                    {"source_ids":[x["source"],b["source"],h["source"]],"joint_execution":["field",co,name,lv,env,j,branch,0,mode],
                     "operator":"candidate","references":[REF,FIXED],"replicates":[0,1]})
        cp,pr,ph=ct["panel"],ct["panel_ref"] or rc["panel"],ct["panel_bard"] or bc["panel"]
        if mode==1 and ct.get("mode")!=mode:
            from .replay import controlled_panel
            cp,pr,ph=controlled_panel(self,co,name,lv,cp,pr,ph,mode)
        ce={"source_ids":[ct["source"],rc["source"],bc["source"]],"operator":"candidate","references":[REF,"Bard" if co else FIXED]}
        for i in range(11):
            for j in range(4):
                put(f"control.{i}.{j}",seat(cp[i][j],pr[i][j],ph[i][j],team),
                    dict(ce,joint_execution=["controlled",co,name,lv,i,j,mode]))
        for j in range(8):
            ix=2*j
            put(f"ward.{j}",seat(ct["ward"][ix][0],rc["ward"][ix][0],bc["ward"][ix][0],team),
                dict(ce,joint_execution=["five-round-ward",co,name,lv,ix,mode]))
        for j in range(3):
            for wide in range(2):
                for am in (0,2):
                    ix=j*8+wide*4+am
                    put(f"alarm.{ix}",seat(ct["alarm"][ix],rc["alarm"][ix],bc["alarm"][ix],team),
                        dict(ce,joint_execution=["alarm",co,name,lv,ix,mode]))
        for j in range(6):
            put(f"civil.{j}",seat(ct["civil"][j],rc["civil"][j],bc["civil"][j],team),
                dict(ce,joint_execution=["civil",co,name,lv,j,mode]))
        return result
    def score_terms(self,identity,level,environment="standard",team="mixed",*,shelf=None,rules=None,day_weights=None,estimand="published"):
        identity=self._shelf(identity,shelf)
        s=SEATS[team];r=self._person(identity,level);co=self._cohort(identity,level)
        region,fraction=self._region(identity,level);mode=self._mode(rules)
        if mode==1 and self.shared_current_budget(identity,level):
            with self._joint_off(identity,level) as v:return v.score_terms(identity,level,environment,team,day_weights=day_weights,estimand=estimand)
        f=0 if environment=="standard" else fraction if environment=="setting" else 1
        local=region if environment=="setting" else environment
        if f and local not in self.envs:raise LookupError(("unknown scenario environment",local))
        # Official seats are anchored in their large-sample campaign. Regional
        # siblings use the same small-sample family and original matched parent.
        if co==0 and f and local!="standard":
            co=1
        base=self._raw(co,identity,level,"standard",s,mode)
        campaign=self._raw(co,identity,level,local,s,mode) if f else base
        cls=r["class_name"]
        if estimand not in ("published","subclass_only"):raise ValueError(("unknown estimand",estimand))
        calibrated=estimand=="published" and co!=0 and cls in CORE and identity not in (REF,FIXED)
        if calibrated:
            pk=cls+PAID
            cohort_parent=pk if identity!=cls and pk in self.names and self._data(co,pk,level,"standard",0)[2] else cls
            payment=self._raw(co,cohort_parent,level,"standard",s,mode)
            anchor=self._raw(0,cls,level,"standard",s,mode)
        pairing=None
        if estimand=="subclass_only":
            pairing=self._parent(identity,level,co)
            pstd=self._raw(pairing.cohort,pairing.parent,level,"standard",s,mode)
            ploc=self._raw(pairing.cohort,pairing.parent,level,local,s,mode) if f else pstd
        custom={}
        if day_weights is not None:
            if isinstance(day_weights,(list,tuple)):
                if len(day_weights)!=5:raise ValueError("this level has five independent adventure days")
                custom={f"day.{5*(tier(level)-1)+j}":float(v) for j,v in enumerate(day_weights)}
            else:
                custom={str(k) if str(k).startswith("day.") else "day."+str(k):float(v) for k,v in day_weights.items()}
            if set(custom)!={k for k in base if k.startswith("day.")} or not all(math.isfinite(v) and v>=0 for v in custom.values()) or sum(custom.values())<=0:
                raise ValueError("supply five nonnegative task weights with positive total")
            total=sum(custom.values());custom={k:.5*v/total for k,v in custom.items()}
        out=[]
        for k,std in base.items():
            value=std["raw_seat_pp"]+f*(campaign[k]["raw_seat_pp"]-std["raw_seat_pp"])
            trace=[{"actor":identity,"cohort":co,"environment":"standard","coefficient":1-f,"source":std["evidence"]}]
            if f:trace.append({"actor":identity,"cohort":co,"environment":local,"coefficient":f,"source":campaign[k]["evidence"]})
            if calibrated:
                value+=anchor[k]["raw_seat_pp"]-payment[k]["raw_seat_pp"]
                trace.extend([{"actor":cohort_parent,"cohort":co,"coefficient":-1,"environment":"standard","source":payment[k]["evidence"]},
                              {"actor":cls,"cohort":0,"coefficient":1,"environment":"standard","source":anchor[k]["evidence"]}])
            weight=custom.get(k,std["default_weight"])
            if pairing:
                control_value=pstd[k]["raw_seat_pp"]+f*(ploc[k]["raw_seat_pp"]-pstd[k]["raw_seat_pp"])
                observed_delta=value-control_value
                parent_trace=[{"actor":pairing.parent,"cohort":pairing.cohort,"coefficient":-(1-f),"environment":"standard",
                               "source":pstd[k]["evidence"],"estimand":"same_book","basis":pairing.basis,"first_feature":pairing.first_feature}]
                if f:parent_trace.append({**parent_trace[0],"coefficient":-f,"environment":local,"source":ploc[k]["evidence"]})
                if level<pairing.first_feature:
                    # One actual funded pre-entry career is on both sides.
                    # Preserve the independent pilot's differing preparations
                    # as observations without calling their delta a grant.
                    trace=[{**v,"coefficient":-v["coefficient"],"inherited_before_entry":True,
                            "unmatched_career_preference_delta_pp":observed_delta} for v in parent_trace]+parent_trace
                    value=0.
                else:
                    value=observed_delta
                    trace+=parent_trace
            external=k if not k.startswith("field.") else k+f".t{tier(level)}"
            out.append({**std,"term_id":external,"raw_seat_pp":value,"default_weight":weight,"contribution_pp":weight*value,"evidence":trace})
        return out
    def level_vector(self,identity,level,environment="standard",team="mixed",*,shelf=None,rules=None,day_weights=None,estimand="published"):
        identity=self._shelf(identity,shelf)
        terms=self.score_terms(identity,level,environment,team,rules=rules,day_weights=day_weights,estimand=estimand)
        subtotal={g:math.fsum(r["contribution_pp"] for r in terms if r["module"]==g) for g in MODULES}
        channels={g:math.fsum(r["contribution_pp"] for r in terms if r["group"]==g) for g in ("days","field","control")}
        ids={k for r in terms for v in r["evidence"] for k in v["source"]["source_ids"]}
        return {"identity":identity,"level":level,"environment":environment,"team":team,"modules_pp":subtotal,"channels_pp":channels,
                "total_pp":math.fsum(channels.values()),"setting_share":self._region(identity,level)[1],"evidence_ids":sorted(ids,key=lambda x:(isinstance(x,str),x))}
    def current_score_terms(self,identity,level,environment="standard",team="mixed",**kwargs):
        return self.score_terms(identity,level,environment,team,rules={"edition":"current"},**kwargs)
    def subclass_difference(self,identity,level,environment="standard",team="mixed",**kwargs):
        return self.level_vector(identity,level,environment,team,estimand="subclass_only",**kwargs)
    def build_score_terms(self,identity,variant,level,environment="standard",team="mixed"):
        from .named_results import terms
        return terms(self.root,identity,variant,level,environment,team)
    def build_controlled_rates(self,identity,variant,level):
        from .named_results import rates
        return rates(self.root,identity,variant,level)
    def build_profile(self,identity,variant,level):
        import gzip,hashlib
        with closing(connection(self.root/"function-builds.sqlite3")) as db:
            r=db.execute("SELECT receipt,description FROM loadout WHERE identity=? AND variant=? AND level=?",(identity,variant,level)).fetchone()
        if not r:raise KeyError((identity,variant,level))
        data=gzip.decompress(r[1])
        if hashlib.sha256(data).hexdigest()!=r[0]:raise ValueError("named functional character signature changed")
        return json.loads(data)
    def build_gate(self,identity,variant,tier,environment="standard"):
        from .named_results import gate
        witness=gate(self.root,identity,variant,tier,environment)
        return witness["cap_start_score"],witness
    def baseline_gate(self,identity,t,environment="standard"):
        row=None
        try:
            row=self.meta.execute("SELECT cap_start,source FROM cap WHERE actor=? AND tier=? AND env=?",
                                  (self.names[identity]["id"],t,int(environment=="setting"))).fetchone()
        except sqlite3.OperationalError:
            pass
        if row:return {"cap_start_score":row[0],"evidence":[row[1]],"numeric_edition":"published"}
        with closing(connection(self.root/"baseline.sqlite3")) as base:
            v=base.execute("SELECT w.cap_start FROM witness w JOIN subject k ON k.id=w.subject WHERE k.key=? AND w.tier=? AND w.environment=?",
                           (identity,t,environment)).fetchone()
        if not v:raise LookupError(("unmeasured tier qualification",identity,t,environment))
        return {"cap_start_score":v[0],"evidence":["signed tier qualification in baseline.sqlite3"],"numeric_edition":"published"}
    def functional_tier_gate(self,identity,t,environment="standard"):
        """Current measured functional tasks with the archived, unchanged damage comparator."""
        if self.current:
            x=self.current.execute("SELECT cap_start_score,record FROM gate_tier WHERE who=? AND tier=? AND environment=?",
                                   (identity,t,environment)).fetchone()
            if x:return {**json.loads(x["record"]),"cap_start_score":x["cap_start_score"],"evidence":["current functional tasks with historical N",identity,t,environment]}
            revised=self.current.execute("SELECT 1 FROM accepted WHERE who=? LIMIT 1",(identity,)).fetchone()
            if revised:raise ReplayRequired({"identity":identity,"tier":t,"missing":"current tier gate has not been confirmed"})
        from .arcana import THEURGY
        if identity==THEURGY or self.names[identity]["class_name"]=="Warlord" and identity.removesuffix(LINKED).endswith("/KT-CLL"):
            raise ReplayRequired({"identity":identity,"tier":t,"missing":"the current edition's signed high-band witnesses"})
        return self.baseline_gate(identity,t,environment)

    def tier_gate(self,identity,t,environment="standard",*,rules=None,shelf=None):
        identity=self._shelf(identity,shelf);mode=self._mode(rules)
        if mode==0:return self.baseline_gate(identity,t,environment)
        if mode==2:
            from .damage_gates import signed_receipt
            proof=signed_receipt(self.root,identity)
            if proof:
                with closing(connection(self.root/proof["gate_file"])) as db:
                    x=db.execute("SELECT cap_start_score,record FROM gate_tier WHERE who=? AND tier=? AND environment=?",
                                 (identity,t,environment)).fetchone()
                if x:return {**json.loads(x["record"]),"cap_start_score":x["cap_start_score"],"numeric_edition":proof["damage_edition"],"evidence":[proof]}
            return self.functional_tier_gate(identity,t,environment)
        raise ReplayRequired({"identity":identity,"tier":t,"missing":"a complete independent set of altered N, joint and peer threshold observations is needed"})
    def gates(self,identity,level,environment="standard",*,rules=None):
        co=self._cohort(identity,level);region,p=self._region(identity,level)
        env=region if environment=="setting" and p else environment if environment not in ("standard","setting") else "standard"
        key=(co,self.names[identity]["id"],level,self.envs[env])
        mode=self._mode(rules)
        rows=[]
        if mode==2 and self.current is not None:
            rows=[{**json.loads(x[0]),"type":"qualification","valid":True} for x in self.current.execute(
                "SELECT record FROM gate_level WHERE who=? AND lv=?",(identity,level))]
        if not rows:
            rows=[dict(r) for r in self.shards[tier(level)].execute("SELECT * FROM gate WHERE cohort=? AND actor=? AND lv=? AND env=?",key)]
            for r in rows:
                r["type"]="qualification";r["unit"]="seat_pp";r["valid"]=mode!=1;r["evidence"]=[r["source"]]
        if mode==2:
            from .damage_gates import JOINT,NORMAL,signed_receipt
            proof=signed_receipt(self.root,identity)
            if proof:
                with closing(connection(self.root/proof["gate_file"])) as db:
                    x=db.execute("SELECT * FROM level_predicate WHERE who=? AND lv=?",(identity,level)).fetchone()
                if x:
                    from dpr.resource_matrix.model import LANES
                    rows=[r for r in rows if r["predicate"] not in (NORMAL,JOINT)]
                    common={"type":"qualification","unit":"seat_pp","threshold":10,"valid":True,"evidence":[proof]}
                    gap=x["current_second_gap_pp"];joint=x["joint_without_N_pp"]
                    rows.append({**common,"predicate":NORMAL,"direct":gap,"passed":bool(x["current_N"]),
                                 "per_lane":dict(zip(LANES,json.loads(x["current_lane_gaps_pp"]),strict=True))})
                    rows.append({**common,"predicate":JOINT,"direct":min(gap,joint) if joint is not None else None,
                                 "joint_geometry_pp":joint,"passed":bool(x["current_joint"])})
        return rows
    def prepared(self,identity,level,window,stock,*,cohort=None,edition='current'):
        co=self._cohort(identity,level) if cohort is None else cohort
        db=self.shards[tier(level)]
        if edition not in ('current','published'):raise ValueError(('unknown fixed preparation edition',edition))
        from .harvest_patch import HARVEST
        changed={}
        if edition=='current' and self.harvest_current and co==1 and identity==HARVEST:
            changed={(n,j):(orig,sign,unpack(body)) for n,j,orig,sign,body in self.current.execute(
                'SELECT c.ordinal,c.alternative,c.previous,c.revised,r.profile FROM harvest_choice c JOIN harvest_profile r ON c.revised=r.sig WHERE c.lv=? AND c.window=? AND c.stock=?',
                (level,window,stock))}
        for row in db.execute("SELECT * FROM selection WHERE cohort=? AND actor=? AND lv=? AND window=? AND stock=? ORDER BY ordinal",
              (co,self.names[identity]["id"],level,window,stock)):
            ids=unpack(row["choices"])
            from .states import expand
            chosen=[db.execute("SELECT sig,profile FROM choice WHERE id=? LIMIT 1",(i,)).fetchone() for i in ids]
            parts=[(c['sig'],expand(db,c['profile'])) for c in chosen]
            for j,(signature,body) in enumerate(parts):
                if (edition=='current' and self.dread_current and co==1 and level>=3
                        and identity=='Pugilist/Hand of Dread/Pugilist2024'):
                    choice=self.meta.execute("SELECT revised,profile FROM dread_choice WHERE previous=?", (signature,)).fetchone()
                    if not choice:raise ValueError(('unmatched pact selection',identity,level,signature))
                    parts[j]=(choice[0],unpack(choice[1]))
                patch=changed.get((row['ordinal'],j))
                if patch:
                    before,after,new=patch
                    if signature!=before:raise ValueError(('unmatched printed preparation',identity,level,signature,before))
                    parts[j]=(after,new)
            yield {"weight":row["weight"],"source":row["source"],"profile_keys":[s for s,b in parts],"profiles":[b for s,b in parts]}
    def transitions(self,trace):
        linked=self.root/"function-causal.sqlite3"
        if linked.is_file():
            with closing(connection(linked)) as causal:
                if causal.execute("SELECT 1 FROM trial WHERE id=?",(trace,)).fetchone():
                    out=[]
                    for x in causal.execute("SELECT * FROM step WHERE trial=? ORDER BY seq",(trace,)):
                        row=dict(x);i=row["seq"]
                        for label in ("before","after"):
                            s=causal.execute("SELECT physical FROM state WHERE id=?",(row[label+"_id"],)).fetchone()
                            row[label+"_state"]=json.loads(s[0]) if s else None
                        row["cost"]=[{**dict(a),"raw":json.loads(a["raw"])} for a in causal.execute("SELECT * FROM cost WHERE trial=? AND seq=?",(trace,i))]
                        row["outcome"]=[{**dict(a),"raw":json.loads(a["raw"])} for a in causal.execute("SELECT * FROM result WHERE trial=? AND seq=?",(trace,i))]
                        row["dependencies"]=[dict(a) for a in causal.execute("SELECT relation,origin FROM link WHERE trial=? AND seq=?",(trace,i))]
                        out.append(row)
                    return out
        result=[]
        for db in self.shards.values():
            for row in db.execute("SELECT * FROM transition WHERE trace=? ORDER BY step",(trace,)):
                v=dict(row)
                for k in ("before_state","costs","after_state","outcome"):
                    if v[k] is not None:v[k]=json.loads(v[k])
                result.append(v)
        return result
    def profile_inputs(self,signature):
        """Access, actual prepared choices, common base state and derived stats have distinct keys."""
        if self.harvest_current:
            changed=self.current.execute('SELECT previous,profile FROM harvest_profile WHERE sig=?',(signature,)).fetchone()
            if changed:
                from .causal import token
                before,body=changed;p=unpack(body);pub=p.get('publication') or {};ch=pub.get('chassis') or {}
                choices=[p.get(k,[]) for k in ('known','free','mastery','arcanum')];access=[p.get(k,[]) for k in ('flex','releasable','shortBook','longBook')]
                stats=[p.get('stat'),p['hp'],p['ac'],p['dc'],p['pb'],p['speed'],p['atts']]
                pools={k:ch[k] for k in sorted(ch) if isinstance(ch[k],(int,float,bool))}
                state=[p.get('slots',[]),{'main':1,'bonus':1,'reaction':1},pools,[]]
                return {'profile':signature,'chosen':{'hash':token([choices,access,p.get('gear',[])]),'choices':choices,'access':access,'gear':p.get('gear',[])},
                        'derived':dict(zip(('hash','modifiers','hp','ac','dc','proficiency','speed','attacks'),(token(stats),*stats),strict=True)),
                        'initial_state':dict(zip(('hash','max_spell_slots','actions','resources','conditions'),(token(state),*state),strict=True)),
                        'printed_named_grants':pub.get('namedGrants',[]),'previous_funded_profile':before}
        first=self.root/f"function-facts-{signature[0]}.sqlite3"
        with closing(connection(first if first.is_file() else self.root/"function-causal.sqlite3")) as db:
            p=db.execute("SELECT * FROM profile WHERE sig=?",(bytes.fromhex(signature),)).fetchone()
            if not p:raise KeyError(signature)
            def data(table,h,lookup=db):
                x=lookup.execute(f"SELECT * FROM {table} WHERE hash=?",(h,)).fetchone()
                if not x:raise LookupError((table,h))
                result={}
                for k,v in dict(x).items():
                    if isinstance(v,bytes):v=zlib.decompress(v).decode()
                    result[k]=json.loads(v) if isinstance(v,str) and v.startswith(("[","{")) else v
                return result
            shard=self.root/f"function-loadout-{p['loadout_hash'][0]}.sqlite3"
            if shard.is_file():
                with closing(connection(shard)) as opt:selected=data("loadout",p["loadout_hash"],opt)
            else:selected=data("loadout",p["loadout_hash"])
            def component(table,key):
                alt=self.root/f"function-facts-{key[0]}.sqlite3"
                if alt.is_file():
                    with closing(connection(alt)) as facts:return data(table,key,facts)
                return data(table,key)
            return {"profile":signature,"chosen":selected,"derived":component("derived",p["derived_hash"]),"initial_state":component("initial_state",p["state_hash"])}
    def replay(self,changes,**coordinate):
        from .replay import replay
        return replay(self,changes,**coordinate)
    def plan(self,changes,**coordinate):
        from .replay import plan
        return plan(self,changes,**coordinate)
