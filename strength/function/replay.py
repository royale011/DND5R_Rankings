"""Plan affected subjects and replay joint resource/scene changes on one shared party, state and random stream."""
from __future__ import annotations

from collections import Counter,defaultdict
from copy import deepcopy
from functools import lru_cache
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from urllib.parse import unquote

from .core import *
from .rules import BANNERS,LABELS,SCC
from .store import ReplayRequired


def canonical(name):
    key=unquote(str(name)).strip().casefold()
    if key in ("silvery barbs","scc","银光锐语","spell:silvery barbs|scc",unquote(SCC).casefold()):return SCC
    for short,resource in BANNERS.items():
        if key in (short,LABELS[resource].casefold(),unquote(resource).casefold()):return resource
    return str(name)


def envelope(changes):
    if changes is None:return {"policy":{},"resources":[],"scenes":[]}
    if isinstance(changes,str):changes={"disabled":[changes]}
    if "disabled" in changes or "disabled_resources" in changes:
        changes={**changes,"resources":[*changes.get("resources",()),*({"op":"ban","id":v} for v in changes.get("disabled",changes.get("disabled_resources",())))]}
    out={"policy":dict(changes.get("policy",{})),"resources":[],"scenes":[dict(r) for r in changes.get("scenes",())]}
    for r in changes.get("resources",()):
        if r.get("op") not in ("ban","modify","add") or not r.get("id"):raise ValueError(("invalid resource operation",r))
        out["resources"].append({**r,"id":canonical(r["id"])})
    for r in out["scenes"]:
        if r.get("op") not in ("mix","order","modify","add"):raise ValueError(("invalid scene operation",r))
    return out


def options(spec):
    before=set();after=set();mode="on";distance=60;rest={};day_weights=None;order=None;carry=False;custom=[];within=None
    banner_ops=[r for r in spec["resources"] if r["id"] in BANNERS.values()]
    if spec["policy"].get("banner_catalog")=="all" or any(r["op"] in ("ban","modify") for r in banner_ops):
        before=set(BANNERS);after=set(BANNERS)
    for r in spec["resources"]:
        rid=r["id"];pars=r.get("parameters",{})
        if rid==SCC:
            if r["op"]=="ban":mode="off"
            elif r["op"]=="modify":
                if set(pars)-{"range_ft"}:raise ReplayRequired({"resource":rid,"missing":"unsupported SCC rule parameter"})
                distance=float(pars.get("range_ft",60))
                if not math.isfinite(distance) or distance<0:raise ValueError("invalid SCC range")
        elif rid in BANNERS.values():
            role=next(k for k,v in BANNERS.items() if v==rid)
            if r["op"]=="add":after.add(role)
            if r["op"]=="ban":after.discard(role)
            if r["op"]=="modify" and pars:
                raise ReplayRequired({"resource":rid,"missing":"new banner behavior requires a typed adapter","parameters":pars})
        else:
            definition=dict(r.get("definition") or pars)
            eligible=definition.get("eligibility",{})
            if eligible and not isinstance(eligible,dict):raise ValueError("eligibility must be a named object")
            definition["eligible_classes"]=definition.get("eligible_classes",eligible.get("classes",eligible.get("eligible_classes",[])))
            definition["min_level"]=definition.get("min_level",eligible.get("min_level",1))
            definition["resource_id"]=rid
            kinds={"skill_proficiency":"trained_skill","grant_skill":"trained_skill","saving_throw_bonus":"save_bonus","grant_save_bonus":"save_bonus"}
            definition["type"]=kinds.get(definition.get("type"),definition.get("type"))
            supported=(r["op"]=="add" and definition.get("type") in ("granted_spell","trained_skill","save_bonus") and definition.get("eligible_classes"))
            if not supported:raise ReplayRequired({"resource":rid,"missing":"a source-backed action, eligible recipients and payment mapping"})
            payment=definition.get("payment",{})
            if definition["type"]!="granted_spell" and not (payment or definition.get("independent_grant")):
                raise ReplayRequired({"resource":rid,"missing":"an actual replaced proficiency/item or an explicit independent source grant"})
            custom.append(definition)
    for r in spec["scenes"]:
        pars=r.get("parameters",{})
        if r["op"]=="mix":day_weights=pars.get("weights",pars.get("day_weights"))
        elif r["op"]=="order":
            if "encounters" in pars:
                from .encounter_order import DAY,PLACES
                places=list(pars["encounters"]);gap=pars.get("rest_between","printed")
                if r["id"]!=f"day.{DAY}" or len(places)!=len(PLACES) or set(places)!=set(PLACES) or gap not in ("printed","short","long","none"):
                    raise ReplayRequired({"scene":r,"missing":"an independently reorderable printed day and all of its actual places"})
                within={"day":DAY,"encounters":places,"rest_between":gap}
                continue
            order=pars.get("order",pars.get("days"));carry=bool(pars.get("carry",False))
            if pars.get("rest_between"):rest["between"]=pars["rest_between"]
        elif r["op"]=="modify" and (r.get("id") in ("rest","short_rest","long_rest") or "rest" in pars):
            q=pars.get("rest",pars)
            if set(q)-{"short","long","max_short","between"}:raise ReplayRequired({"scene":r,"missing":"unsupported rest rule"})
            rest.update(q)
        else:raise ReplayRequired({"scene":r,"missing":"typed scene sequence, target and success condition"})
    return {"before_flags":before,"flags":after,"scc":mode,"range":distance,"rest":rest,"weights":day_weights,"order":order,"carry":carry,"custom":custom,"within":within}


def plan(store,changes,*,identity=None,level=None,environment="standard",team="mixed",shelf=None,task_id=None,**kwargs):
    spec=envelope(changes);sig=hashlib.sha256(packed(spec).encode()).hexdigest()
    out={"status":"ready","changes_sha256":sig,"affected":[],"inherited":[],"required_inputs":[]}
    try:opt=options(spec)
    except ReplayRequired as e:
        out.update(status="needs_input",required_inputs=[e.args[0]]);return out
    if identity is None or level is None:
        out.update(status="needs_coordinate",required_inputs=["identity","level"])
        return out
    identity=store._shelf(identity,shelf);who=store._person(identity,level);t=tier(level)
    ids=[r["id"] for r in spec["resources"]];books=who["class_name"]=="Warlord" and identity.removesuffix(LINKED).endswith("/KT-CLL")
    if any(r["id"]==SCC for r in spec["resources"]):
        peers={k for k in CORE if k!=who["class_name"]}|{"Bard",identity}
        from strength.damage.store import parse_name
        out["qualification_damage_dependencies"]=[{"identity":parse_name(key)[0],"shelf":parse_name(key)[1],"level":lv2,
             "view":"N","lanes":["close_sustained","ranged_sustained","close_burst","ranged_burst","close_aoe","ranged_aoe"],
             "role":"subject" if key==identity else "fixed_bard_and_or_other_class"}
            for lv2 in range(1,who["cap"]+1) if tier(lv2)==t for key in sorted(peers)]
    banners=bool(opt["flags"]!=opt["before_flags"])
    affected_slots=banners and books and level>=5
    if banners and books and not affected_slots:out["inherited"].append({"resource_ids":[x for x in ids if x in BANNERS.values()],"reason":"the fixed T1 inventory has no eligible rarity"})
    if banners and not books:out["inherited"].append({"resource_ids":[x for x in ids if x in BANNERS.values()],"reason":"neither candidate, replacement, Guard, Guide nor fixed Bard qualifies to attune under this bookshelf"})
    tasks=[task_id] if task_id else [*(f"day.{i}" for i in range(5*(t-1),5*t)),*(f"field.{i}.{j}" for i in range(17) for j in range(2)),
                                   *(f"control.{i}.{j}" for i in range(11) for j in range(4)),*(f"ward.{i}" for i in range(8)),
                                   *(f"alarm.{i}" for i in range(0,24,2)),*(f"civil.{i}" for i in range(6))]
    role_classes={who["class_name"],"Ref","Guard","Guide","Bard"}
    applicable=[d for d in opt["custom"] if level>=int(d["min_level"]) and role_classes.intersection(d["eligible_classes"])]
    peer_only=[d for d in opt["custom"] if level>=int(d["min_level"]) and set(CORE).intersection(d["eligible_classes"]) and d not in applicable]
    for d in opt["custom"]:
        if d not in applicable and d not in peer_only:
            out["inherited"].append({"resource_ids":[d["resource_id"]],"reason":"no lawful candidate, ordinary or fixed party member, or competing main class at this level"})
    if peer_only:out["qualification_only_resources"]=[r["resource_id"] for r in peer_only]
    real=affected_slots or opt["rest"] or opt["carry"] or opt["range"]!=60 or applicable or peer_only
    for task in tasks:
        tkind=task.split(".")[0]
        if tkind not in ("day","field","control","ward","alarm","civil"):raise ValueError(("unknown task",task))
        if real or opt["within"] and task==f"day.{opt['within']['day']}":
            method="execute_joint"
        elif opt["scc"]=="off":
            method="recorded_joint" if tkind in ("day","field") else "execute_joint"
        elif opt["weights"] or opt["order"]:
            method="reweight_independent_scales" if tkind=="day" else "reuse"
        else:method="reuse"
        record={"task_id":task,"actors":[identity,REF,"Guard","Guide",FIXED],"resource_ids":ids,
                "dependency":"actual character, fixed alternatives and visible hostile opportunity" if ids else "timing and scenario preparation",
                "execution":method}
        (out["inherited"] if method=="reuse" else out["affected"]).append(record)
    return out


def _compute_allowed():
    if os.name=="nt":
        policy=ROOT/"tmp/strength-vectors/execution-policy.json"
        if policy.is_file() and json.loads(policy.read_bytes()).get("new_local_cpu_workers") is False:
            raise ReplayRequired({"host":"NERO-FLOW","reason":"the configured execution policy disables local CPU workers"})


@lru_cache(256)
def _control_result(co,who,lv,mode,flags):
    _compute_allowed()
    job={"cohort":co,"identity":who,"level":lv,"mode":mode,"flags":list(flags)}
    version=hashlib.sha256((Path(__file__).with_name("control_worker.py")).read_bytes()+
                           (PUB/"warlord_banner_profiles.py").read_bytes()+packed(job).encode()).hexdigest()
    cached=ROOT/"tmp/strength-vectors/function-controls"/(version+".json.gz")
    if cached.is_file():
        saved=json.loads(gzip.decompress(cached.read_bytes()))
        if isinstance(saved,dict) and "panel" in saved:return saved
    proc=subprocess.run([sys.executable,"-B","-m","strength.function.control_worker"],input=packed(job).encode(),
                        stdout=subprocess.PIPE,stderr=subprocess.PIPE,cwd=ROOT)
    if proc.returncode:raise ReplayRequired({"missing":"independent paid task source", "detail":proc.stderr.decode(errors="replace")[-1100:],**job})
    data=json.loads(proc.stdout.splitlines()[-1]);m=data["panel"]
    if len(m)!=3 or any(len(b)!=11 or any(len(v)!=4 for v in b) for b in m):
        raise ValueError("panel execution returned incomplete role observations")
    from strength.storage import atomic_bytes
    cached.parent.mkdir(parents=True,exist_ok=True);atomic_bytes(cached,gzip.compress(packed(data).encode(),mtime=0))
    return data


def _panel_run(co,who,lv,mode,flags):
    return _control_result(co,who,lv,mode,flags)["panel"]


def controlled_panel(store,co,name,lv,cp,pr,ph,mode):
    if not mode:return cp,pr,ph
    file=store.counterfactual_file(lv)
    if file:
        import sqlite3
        with sqlite3.connect(file.resolve().as_uri()+"?mode=ro",uri=True) as db:
            row=db.execute("SELECT subject,ordinary,fixed FROM panel WHERE study='scc-off' AND cohort=? AND who=? AND lv=?",(co,name,lv)).fetchone()
        if row:
            import zlib
            return tuple(json.loads(zlib.decompress(v)) for v in row)
    return _panel_run(co,name,lv,"off",())


def frozen_profile(raw,mode):
    sys.path.insert(0,str(PUB)) if str(PUB) not in sys.path else None
    from barbs_profiles import normalize_profile
    return normalize_profile(raw,mode)


def _custom(raw,definitions):
    if not definitions:return raw
    p=deepcopy(raw)
    skill=("Athletics","Stealth","Tools","Investigation","Arcana","Perception","Survival","Insight","Persuasion","Deception","Intimidation","Nature","Medicine")
    ability=("str","dex","con","int","wis","cha")
    for d in definitions:
        if p["cls"] not in d["eligible_classes"] or p["level"]<int(d.get("min_level",1)):continue
        eligibility=d.get("eligibility",{})
        if eligibility.get("required_prepared") and eligibility["required_prepared"] not in p.get("known",[]):continue
        if eligibility.get("requires_item") and eligibility["requires_item"] not in p.get("gear",[]):continue
        if eligibility.get("requires_feature") and not any(q.get("name")==eligibility["requires_feature"] for q in (p.get("publication") or {}).get("rules",())):continue
        pay=d.get("payment",{})
        if d["type"]=="trained_skill" and d["skill"] in p.get("trained",[]):continue
        if pay.get("type")=="replace_skill":
            old=pay["skill"]
            if old not in p.get("trained",()) or old not in skill:continue
            attr_by={"Athletics":0,"Stealth":1,"Tools":1,"Investigation":3,"Arcana":3,"Perception":4,"Survival":4,"Insight":4,
                     "Persuasion":5,"Deception":5,"Intimidation":5,"Nature":3,"Medicine":4}
            if p["skills"][skill.index(old)]!=p["stat"][attr_by[old]]+p["pb"]:continue
            p["trained"]=[n for n in p["trained"] if n!=old];p["skills"][skill.index(old)]-=p["pb"]
        elif pay.get("type")=="replace_item":
            old=pay["item"]
            if old not in p.get("gear",()):continue
            if old not in ("cloak","ring","gloves","soft","jug","stones","helm","cape","bangle","cube","crystal"):
                raise ReplayRequired({"resource":d["resource_id"],"missing":"item-specific displacement behavior","item":old})
            p["gear"]=[n for n in p["gear"] if n!=old]
            if old in ("cloak","ring"):
                p["ac"]-=1;p["save"]=[n-1 for n in p["save"]]
            if old=="gloves":p["skills"][skill.index("Tools")]-=5
        elif pay and pay.get("type") not in ("independent_grant","replace_prepared"):
            raise ReplayRequired({"resource":d["resource_id"],"missing":"declared payment is not executable","payment":pay})
        if pay.get("type")=="replace_prepared":d={**d,"remove_prepared":pay["spell"]}
        if d["type"]=="granted_spell":
            if d.get("remove_prepared"):
                n=d["remove_prepared"]
                if n not in p.get("releasable",[]):continue
                p["known"]=[x for x in p["known"] if x!=n];p["releasable"]=[x for x in p["releasable"] if x!=n]
            elif not d.get("always_prepared"):raise ReplayRequired({"definition":d,"missing":"declare an independent grant or a real replaced preparation"})
            p["known"]=list(dict.fromkeys([*p.get("known",[]),d["spell"]]))
            if d.get("free"):p["free"]=list(dict.fromkeys([*p.get("free",[]),d["spell"]]))
        elif d["type"]=="trained_skill":
            name=d["skill"]
            if name not in skill:raise ValueError(("unknown skill",name))
            if name not in p.get("trained",[]):
                p["trained"]=[*p.get("trained",[]),name];p["skills"][skill.index(name)]+=p["pb"]
        elif d["type"]=="save_bonus":
            p["save"][ability.index(d["ability"])]+=int(d["amount"])
        p.setdefault("vectorChoices",[]).append({"source":d["resource_id"],"type":d["type"],"payment":pay or d.get("independent_grant")})
    return p


def packet(store,identity,level,environment,team,opt,*,task,variant="after",samples=512,screen=48,rep=0,
           stock=None,locked=False,trace_samples=1,trace_limit=100,forced_flags=None,cohort=None):
    import zlib
    sys.path.insert(0,str(PUB)) if str(PUB) not in sys.path else None
    from warlord_banner_profiles import choices,apply_raw
    co=store._cohort(identity,level) if cohort is None else cohort;who=store.names[identity];region=environment
    if region=="setting":region=store._region(identity,level)[0]
    mode=opt["scc"] if variant=="after" else "on"
    flag_set=opt["flags"] if variant=="after" else opt["before_flags"]
    label="warlord316" if who["class_name"]=="Warlord" and identity.removesuffix(LINKED).endswith("/KT-CLL") else "standard"
    cworld=4 if label=="warlord316" else co
    world=store.meta.execute("SELECT data FROM world WHERE cohort=?",(cworld,)).fetchone()
    if world is None:raise ReplayRequired({"missing":"frozen world", "cohort":cworld})
    world=json.loads(gzip.decompress(world[0]))
    from .harvest_patch import HARVEST,WIND
    if identity==HARVEST and level>=5 and getattr(store,'harvest_current',False):
        permission=world['publishedTables'][HARVEST]
        if permission['books']!=['UAWizardRevisited']:raise ValueError('unexpected source permission for the named Harvest grant')
        permission['named']=list(dict.fromkeys([*permission['named'],WIND]))
    from .heliana import TARGETS,portfolio,biomancy_spells
    special=identity in TARGETS and level>=3 and opt.get("heliana_current",store.current is not None)
    if special:label+=":heliana";world["bioSpellNames"]=sorted(biomancy_spells())
    from .missiles import TARGETS as missile_owners
    missile=identity in missile_owners and level>=3 and opt.get("missile_current",store.current is not None)
    if missile:label+=":missiles"
    from .steel import KEY as SMITH
    if identity==SMITH and level>=3 and opt.get("steel_current",store.current is not None):label+=":steel"
    if opt.get("within") and variant=="after" and task==f"day.{opt['within']['day']}" and region=="standard":
        label+=":meetings";world["vectorMeetings"]=opt["within"]
    profiles=[];memo={}
    def add(raw):
        s=packed(raw)
        if s not in memo:memo[s]=len(profiles);profiles.append(raw)
        return memo[s]
    family={}
    for role,key,cc in (("candidate",identity,co),("reference",REF,co),("bard",FIXED,0)):
        windows=[]
        for win in range(4):
            holdings=[]
            for kit in range(4):
                base=list(store.prepared(key,level,win,kit,cohort=cc))
                if not base and key==FIXED:raise ReplayRequired({"missing":"fixed official Bard selection", "level":level})
                if not base:raise ReplayRequired({"missing":"actual character choice", "identity":key,"window":win,"stock":kit})
                blend=defaultdict(float)
                for term in base:
                    additions=opt["custom"] if variant=="after" else []
                    imgs=[frozen_profile(_custom(frozen_profile(p,'legacy'),additions),mode) if additions else frozen_profile(p,mode) for p in term["profiles"]]
                    if missile and role=="candidate":
                        for p in imgs:p["publication"]={**p["publication"],"fundedMissileMage":True}
                    if role=="candidate" and special:
                        options_by=[portfolio(p,key,preserve_paid=opt.get('paid_grants_current',getattr(store,'paid_grants_current',False)),regime=mode) for p in imgs]
                        for picks in zip(*options_by,strict=True):
                            if any(abs(p[0]-picks[0][0])>1e-12 for p in picks):raise ValueError(("inconsistent funded choices across mutually exclusive forms",key,level))
                            blend[tuple(add(p[1]) for p in picks)]+=term["weight"]*picks[0][0]
                        continue
                    first=imgs[0];sub=first.get("publication",{}).get("warlordPack",{})
                    if flag_set and sub:
                        paid=choices(key,level,kit,related=key.endswith(LINKED),weapon_kit=sub.get("kit","ranged"),
                                    inventory=first["gear"],excluded=set(BANNERS)-set(flag_set))
                    else:paid=()
                    if forced_flags is not None and paid and (stock is None or stock==kit):
                        paid=tuple(c for c in paid if set(c.flags)==set(forced_flags))
                        if not paid:raise ReplayRequired({"missing":"requested banner loadout cannot be supplied", "stock":kit,"level":level})
                    if paid:
                        total=sum(c.weight for c in paid)
                        for c in paid:
                            ids=tuple(add(apply_raw(p,c)) for p in imgs)
                            blend[ids]+=term["weight"]*c.weight/total
                    else:blend[tuple(add(p) for p in imgs)]+=term["weight"]
                holdings.append([[list(ids),mass] for ids,mass in blend.items()])
            windows.append(holdings)
        family[role]=windows
    kind,*number=task.split(".")
    if kind not in ("day","field"):raise ReplayRequired({"missing":"joint controlled task executable","task":task})
    idx=int(number[0]);branch=int(number[1]) if len(number)>1 else 0
    n=int(samples);screen=int(screen)
    if n<1 or screen<1:raise ValueError("positive independent samples required")
    t=tier(level);mass=(.25,.5,.65,.75)[t-1]
    route=opt["order"] or [idx]
    if kind=="day" and (not route or any(type(i)is not int or i<5*(t-1) or i>=5*t for i in route)):
        raise ValueError(("each day on this one-level schedule must be an actual same-tier day",level,route))
    seeds=(870251,1208749 if co==0 else 431887) if kind=="day" else (1512201,8804107)
    training=(290117,913991 if co else 290117)[rep] if kind=="day" else 492713
    official={}
    if co==0:
        from .official_plans import selected
        plan=getattr(store,'nova_plan',selected)(identity,level)
        if plan!='original':official['official_day_preparation']=plan
    return label,{"world":world,"profiles":profiles,"families":family,"identities":{"candidate":identity,"reference":REF,"bard":"Bard"},"gear":[1-mass,*([mass/3]*3)],
        **official,
        "vectorArcana":identity=="Wizard/Theurgy/Arcana Domain/AU" and level>=3,
        "days":route if variant=="after" else sorted(route),"carry":opt["carry"] and variant=="after","rest":opt["rest"] if variant=="after" else {},
        "barbsRange":opt["range"] if variant=="after" else 60,"kind":kind,"task":idx,"branch":branch,"locked":bool(locked),
        "team":team,"level":level,"region":region,"mode":mode,"stock":stock,"samples":n,"screen":screen,"seed":seeds[rep],
        "train":training,"policies":([0,1,2,3] if kind=="day" else [2,0,1] if idx<3 else [0]),
        "traceSamples":trace_samples,"traceLimit":trace_limit}


def execute(store,pack):
    from .kernel import materialize
    _compute_allowed()
    label,data=pack
    plan=data.get('official_day_preparation')
    if plan:
        from .official_plans import apply
        clean={k:v for k,v in data.items() if k!='official_day_preparation'}
        if 'jobs' in data:
            out=[None]*len(data['jobs'])
            for is_day in (False,True):
                group=[(i,j) for i,j in enumerate(data['jobs']) if (j.get('kind',data['kind'])=='day')==is_day]
                if not group:continue
                partial={**clean,'jobs':[j for i,j in group]}
                values=execute(store,(label,apply(partial,plan) if is_day else partial))
                for (i,_),v in zip(group,values,strict=True):out[i]=v
            return out
        data=apply(clean,plan) if data['kind']=='day' else clean
    root=materialize(store,label)
    result=subprocess.run(["node",str(root/"function_vector_driver.mjs")],input=packed(data).encode(),capture_output=True,check=False)
    if result.returncode:raise ValueError(("scenario execution failed",result.stderr.decode(errors="replace")[-3000:]))
    return json.loads(result.stdout)


def replay(store,changes,*,identity=None,level=None,environment="standard",team="mixed",shelf=None,task_id=None,**kwargs):
    spec=envelope(changes);job=plan(store,spec,identity=identity,level=level,environment=environment,team=team,shelf=shelf,task_id=task_id)
    result={"status":job["status"],"plan":job,"outcomes":[],"transitions":[],"evidence":[],"missing":job["required_inputs"]}
    if job["status"]!="ready":return result
    identity=store._shelf(identity,shelf);opt=options(spec)
    funded_banner=store.names[identity]["class_name"]=="Warlord" and identity.removesuffix(LINKED).endswith("/KT-CLL") and level>=5
    if funded_banner and store.current and not any(r["id"] in BANNERS.values() for r in spec["resources"]):
        opt["before_flags"]=set(BANNERS);opt["flags"]=set(BANNERS)
    if "initial" in kwargs and "events" in kwargs:
        from .actions import walk
        before=walk(kwargs["initial"],kwargs["events"],seed=kwargs.get("seed",1),rules={"excluded":set(BANNERS)-opt["before_flags"]})
        after=walk(kwargs["initial"],kwargs["events"],seed=kwargs.get("seed",1),
                    rules={"excluded":(({"scc"} if opt["scc"]=="off" else set())|set(BANNERS)-opt["flags"]),"barbs_range_ft":opt["range"]})
        result.update(status="complete",outcomes=[{"before":before["final"],"after":after["final"],"unit":"typed actor state"}],
                      transitions=[{"world":side,**e} for side,trial in (("before",before),("after",after)) for e in trial["transitions"]],
                      evidence=["typed real action, matched clock and physical draws"])
        return result
    if not job["affected"] or all(r["execution"]=="reweight_independent_scales" for r in job["affected"]):
        regime={"edition":"current"} if store.current is not None else None
        terms=store.score_terms(identity,level,environment,team,day_weights=opt["weights"],rules=regime)
        mark=store.tier_gate(identity,tier(level),environment,rules=regime)
        result.update(status="complete",score_terms=terms,eligibility=store.gates(identity,level,environment,rules=regime),
                      tier_gate=mark,tier_gates=[{"tier":tier(level),**mark}])
        return result
    if task_id is None:
        if opt["within"] and not spec["resources"] and not opt["rest"] and not opt["carry"]:
            from .encounter_order import scores
            try:
                result["score_terms"],result["outcomes"]=scores(store,identity,level,environment,team,opt)
                tags=json.loads(store.meta.execute("SELECT tags FROM scenario WHERE id=?",(opt["within"]["day"],)).fetchone()[0])
                if set(tags)&{"控反","双岗"}:raise ReplayRequired({"missing":"changed day participates in a high-band threshold"})
                mark=store.tier_gate(identity,tier(level),environment,rules={"edition":"current"} if store.current else None)
                result.update(status="complete",tier_gates=[{"tier":tier(level),**mark}],gate_replay_required=False,
                              evidence=["two independently accessible allied meetings, one prior clue, same party and resource state, ship departure checked when that agreement is made"])
            except ReplayRequired as e:result.update(status="requires_measurement",missing=[e.args[0]])
            return result
        only_scc=all(r["id"]==SCC and r["op"]=="ban" for r in spec["resources"]) and not spec["scenes"]
        all_flags={r["id"] for r in spec["resources"]}==set(BANNERS.values()) and len(spec["resources"])==4
        joint_source=all_flags and not spec["scenes"] and all(r["op"]==spec["resources"][0]["op"] for r in spec["resources"])
        if joint_source:
            enabled=spec["resources"][0]["op"]=="add"
            mode={"edition":"current"} if enabled else None
            try:
                result["score_terms"]=store.score_terms(identity,level,environment,team,rules=mode)
                result["eligibility"]=store.gates(identity,level,environment,rules=mode)
                result["tier_gate"]=store.tier_gate(identity,tier(level),environment,rules=mode)
                result["tier_gates"]=[{"tier":tier(level),**result["tier_gate"]}]
                result["evidence"]=["all four sources confirmed in the same inventory, two hands, four seats and one action ledger"]
            except ReplayRequired as e:result["missing"]=[e.args[0]]
        elif store.shared_current_budget(identity,level) and (only_scc or opt["custom"] or opt["range"]!=60 or any(r["id"] in BANNERS.values() for r in spec["resources"])):
            from .variant import VariantStore
            from .gates import functional,damage_and_joint
            try:
                with VariantStore(store,identity,level,opt) as v:
                    result["score_terms"]=v.score_terms(identity,level,environment,team,day_weights=opt["weights"])
                    result["eligibility"]=functional(v,identity,level,environment,mode=3) if opt["range"]==60 else []
                    result["evidence"]=[{"joint_current_execution":v.receipt,"full_inventory":sorted(opt["flags"]),"spell_regime":opt["scc"]}]
                    if opt["scc"]=="on" and opt["range"]==60:result["eligibility"]+=damage_and_joint(v,identity,level,mode=3)
                    else:result["gate_status"]="full-tier peer and unassisted-DPR counterfactuals are still required"
                result["gate_replay_required"]=True
            except ReplayRequired as e:result["missing"]=[e.args[0]]
        elif only_scc:
            values=store.observations(identity,level,environment,team,rules={"disabled":[SCC]})
            result["outcomes"].append({"coordinate":"complete joint day and field matrix","days":values["days"],"fields":values["fields"]})
            try:
                result["score_terms"]=store.score_terms(identity,level,environment,team,rules={"disabled":[SCC]})
                result["eligibility"]=store.gates(identity,level,environment,rules={"disabled":[SCC]})
                result["gate_status"]="requires matching unassisted-DPR, dual-role and full-stage counterfactual peer witnesses"
                result["gate_replay_required"]=True
            except ReplayRequired as e:result["missing"]=[e.args[0]]
        else:result["missing"]=[{"reason":"select affected task coordinates or apply the complete measured edition"}]
        if result.get("gate_replay_required") and not result["missing"]:
            from .intervention_gate import calculate
            options_for_damage={k:kwargs.get(k) for k in ("damage_edition","damage_variant_dir")}
            if opt["scc"]=="on" or any(options_for_damage.values()):
                try:
                    cache=getattr(store,"_intervention_gate_cache",None)
                    if cache is None:cache=store._intervention_gate_cache={}
                    checkpoint=kwargs.get("damage_variant_dir")
                    stamp=(Path(checkpoint)/"damage.sqlite3").stat().st_mtime_ns if checkpoint and (Path(checkpoint)/"damage.sqlite3").is_file() else None
                    gate_key=(identity,tier(level),environment,job["changes_sha256"],str(checkpoint),stamp,kwargs.get("damage_edition"))
                    if gate_key not in cache:
                        cache[gate_key]=calculate(store,identity,tier(level),environment,opt,**options_for_damage)
                    result["tier_gates"]=[cache[gate_key]];result["gate_replay_required"]=False
                    result["eligibility"]=next(rows for real,rows in cache[gate_key]["actual_level_witnesses"] if real==level)
                except (ReplayRequired,FileNotFoundError) as e:
                    result["gate_status"]=e.args[0]
        result["status"]="requires_measurement" if result["missing"] else "complete"
        return result
    if task_id.startswith("control."):
        _,axis,case=task_id.split(".");axis=int(axis);case=int(case)
        if not 0<=axis<11 or not 0<=case<4:raise ValueError(("unknown controlled case",task_id))
        if store.shared_current_budget(identity,level) and not funded_banner:
            result.update(status="requires_measurement",missing=[{"reason":"an intervened independent Arcana case requires the current shared-pool decorator"}])
            return result
        from .typed_control import measure
        try:
            _compute_allowed()
            for arm in ("before","after"):
                panel=measure(store._cohort(identity,level),identity,level,opt,arm)["panel"]
                for n,role in enumerate(("candidate","ordinary","fixed_bard")):
                    result["outcomes"].append({"world":arm,"actor":role,"task_id":task_id,"mean":panel[n][axis][case],"unit":"delivery_fraction"})
            result.update(status="complete",evidence=["reinstantiated paid characters and both real comparison seats in the same independent task"])
        except ReplayRequired as e:result.update(status="requires_measurement",missing=[e.args[0]])
        return result
    method=job["affected"][0]["execution"] if job["affected"] else "reuse"
    current_domain=store.shared_current_budget(identity,level)
    if method=="recorded_joint" and not funded_banner and not current_domain and not kwargs.get("force_execution"):
        kind,*parts=task_id.split(".");coordinates=list(map(int,parts));samples=[]
        for variant in (None,{"disabled":[SCC]}):
            data=store.observations(identity,level,environment,team,rules=variant)
            if kind=="day":r=[x for x in data["days"] if x["di"]==coordinates[0]]
            else:r=[x for x in data["fields"] if x["job"]==coordinates[0] and x["branch"]==coordinates[1] and x["locked"]==int(kwargs.get("locked",False))]
            samples.append(r)
        result.update(status="complete",outcomes=[{"task_id":task_id,"before":samples[0],"after":samples[1],"unit":"joint delivery fraction"}],
                      evidence=["same role, resources, profile selection and confirmation seeds; separately executed whole worlds"])
        return result
    try:
        runs={}
        for variant in ("before","after"):
            settings={k:v for k,v in kwargs.items() if k in ("samples","screen","rep","stock","locked","trace_samples","trace_limit","forced_flags")}
            if variant=="before":settings.pop("forced_flags",None)
            runs[variant]=execute(store,packet(store,identity,level,environment,team,opt,task=task_id,variant=variant,**settings))
        for variant,run in runs.items():
            for seat_name,val in run["seats"].items():
                for i,steps in enumerate(val["traces"]):
                    result["transitions"].extend({"world":variant,"seat":seat_name,"sample":i,**v} for v in steps)
                result["outcomes"].append({"task_id":task_id,"world":variant,"actor":seat_name,"unit":"joint delivery and real resource counts",
                                           "mean":val["mean"],"policy":val["policy"],"samples":run["samples"],"seed":run["seed"]})
        result["status"]="complete"
        result["evidence"]=["new complete task execution; all permitted participants share one rule regime and one confirmation world"]
    except ReplayRequired as e:
        result.update(status="requires_measurement",missing=[e.args[0]])
    return result
