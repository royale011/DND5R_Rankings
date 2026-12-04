"""Check a whole numerical edition against the signed roster, then activate it."""
from __future__ import annotations
from collections import Counter,defaultdict
from contextlib import closing
from math import fsum,isfinite
from pathlib import Path
import gzip
import hashlib
import json
import os
import sqlite3
from .assignment import policy
from .handoff import COLUMNS
from .query import NeedsReplay
from .store import LANES,connection,digest,file_sha,get_meta,packed,set_meta,unpack

def scope_cells(root,db):
    from strength.scope import public_keys
    public=public_keys(root);seen=set();keys={};caps={}
    with closing(connection(root/"resource-index.sqlite3")) as resources:
        caps={r[0]:r[1] for r in resources.execute("SELECT identity,limit_level FROM career")}
    for r in db.execute("""SELECT i.id who,i.identity,i.shelf,i.base,i.method,c.id cell,c.level,c.lane FROM cell c
                    JOIN identity i ON i.id=c.who ORDER BY i.identity,i.shelf,c.level,c.lane"""):
        name=r["identity"];book=r["shelf"];lv=r["level"];lane=r["lane"]
        if name not in public and not name.endswith(" [已付款本职]") and name not in ("EldritchKnight","ValorTurret"):continue
        if name in public:seen.add(name)
        if lane not in LANES or lv<1 or lv>(caps.get(name) or 20):raise ValueError(("outside printed levels",name,lv,lane))
        keys[r["cell"]]=(r["who"],name,book,lv,lane,r["base"],r["method"])
    if seen!=public:raise ValueError(("missing or extra graded identity",sorted(public-seen),sorted(seen-public)))
    levels=defaultdict(set)
    for _,name,shelf,lv,lane,*_ in keys.values():levels[name,shelf].add((lv,lane))
    for (name,shelf),found in levels.items():
        expected={(lv,lane) for lv in range(1,(caps.get(name) or 20)+1) for lane in LANES}
        if expected!=found:raise ValueError(("registered but unpublished level or missing cell",name,shelf,sorted(expected-found),sorted(found-expected)))
    return keys,public

def actual_gaps(root,db,edition,expected):
    current={r[0] for r in db.execute("SELECT cell FROM current_cell WHERE edition=?",(edition,))}
    return [list(expected[k][1:5]) for k in sorted(expected.keys()-current)]

def sources_ready(root):
    failed=[]
    for folder in ("pc-incoming/failed","priority/failed"):
        base=root/"damage-work"/folder
        failed.extend(str(f.relative_to(root)) for f in base.glob("*.json"))
    return failed

def check(output_dir,*,deep=False,write_changes=False):
    root=Path(output_dir);ed=policy()["edition"]
    with closing(connection(root/"damage.sqlite3")) as db:
        expected,public=scope_cells(root,db);gaps=actual_gaps(root,db,ed,expected);total=len(expected);fixed=0
        by_role=defaultdict(lambda:{"identities":set(),"identity_levels":set(),"cells":0})
        for _,name,shelf,lv,lane,cls,method in expected.values():
            role="paid_parent" if name.endswith(" [已付款本职]") else "reference_build" if name in ("EldritchKnight","ValorTurret") else method
            group=by_role[role,shelf];group["identities"].add(name);group["identity_levels"].add((name,lv));group["cells"]+=1
        by_role={role+" / "+shelf:{"identities":len(vals["identities"]),"eligible_identity_levels":len(vals["identity_levels"]),"cells":vals["cells"]} for (role,shelf),vals in sorted(by_role.items())}
        quarantined=sources_ready(root)
        if gaps or quarantined:
            return {"edition":ed,"complete":False,"ranked_identities":len(public),"expected_cells":total,"signed_cells":total-len(gaps),
                    "missing_count":len(gaps),"first_missing":gaps[:15],"unresolved_receipts":quarantined}
        from .source_revision import stale
        revisions=stale(db,ed,root)
        if revisions:return {"edition":ed,"complete":False,"expected_cells":total,"signed_cells":total,"stale_source_cells":len(revisions),"examples":revisions[:12]}
        from .profile_census import read_census,shares_hash
        expected_choices,census=read_census(root)
        changes=[];max_diff=0.;digest_rows=hashlib.sha256();screens={};errors=[];supplemental=Counter();unique={}
        matching=defaultdict(dict)
        for cell,(who,name,shelf,lv,lane,cls,method) in expected.items():
            q=db.execute("SELECT * FROM current_cell WHERE edition=? AND cell=?",(ed,cell)).fetchone()
            if any(not isfinite(q[k]) or not -1e-8<=q[k]<=100+1e-8 for k in COLUMNS):raise ValueError(("invalid effective percentage",name,lv,lane))
            if q["unit"]>q["central"]+1e-10 or q["n_unit"]>q["n"]+1e-10 or q["own_unit"]>q["own"]+1e-10:
                raise ValueError(("deployment share exceeds total effect",name,shelf,lv,lane))
            p=db.execute("SELECT n,own,proof FROM personal WHERE cell=?",(cell,)).fetchone()
            if float(p["n"])!=q["n"] or float(p["own"])!=q["own"]:
                changes.append((name,shelf,lv,lane,p["n"],repr(q["n"]),p["own"],repr(q["own"]),p["proof"],q["proof"]))
            digest_rows.update((digest((name,shelf,lv,lane,q["proof"],*[q[k] for k in COLUMNS]))+"\n").encode())
            terms=list(db.execute("""SELECT f.profile,f.weight,f.measurement,f.receipt,v.sha256 FROM current_fixed f
                          LEFT JOIN current_value v ON v.measurement=f.measurement WHERE f.edition=? AND f.who=? AND f.level=? AND f.lane=?
                          ORDER BY f.profile""",(ed,who,lv,lane)))
            if not terms or any(t["sha256"] is None for t in terms) or len(terms)!=q["profile_count"] or digest([tuple(t)[:4] for t in terms])!=q["proof"]:
                raise ValueError(("fixed inputs do not match the signed total",name,shelf,lv,lane))
            if abs(fsum(float(t["weight"]) for t in terms)-1)>1e-11:raise ValueError(("acquisition percentages",name,lv,lane))
            realized=len(terms),shares_hash([float(t['weight']) for t in terms])
            if expected_choices.get((name,shelf,lv))!=realized:
                raise ValueError(('actual source purchased portfolio cardinality or exact weights differ',name,shelf,lv,lane,realized,expected_choices.get((name,shelf,lv))))
            if deep and write_changes:
                from .matching import observation
                matching[name,shelf,lv,cls][lane]=observation(terms,q)
            fixed+=len(terms)
            if not deep:continue
            groups=[[] for _ in COLUMNS];uncertainty=[]
            for t in terms:
                from .ex_screen import compact,apply_compact
                k=t["measurement"],lane.rsplit("_",1)[1]
                if k not in unique:
                    body=db.execute("SELECT body FROM current_value WHERE measurement=?",(t["measurement"],)).fetchone()[0]
                    if digest(body)!=t["sha256"]:raise ValueError(("modified physical payload",t["measurement"]))
                    value=unpack(body);nums=[value[v][col] for col in ("attributed","pct","unitAttributed") for v in ("N","own")]
                    nums.extend(value[x] for x in ("base","unit","scarce","rich"))
                    from .uncertainty import bound
                    unique[k]=(tuple(nums),value.get("source_state_kernel"),bound(value),compact(value,lane))
                nums,extra,se,screen=unique[k]
                if extra:supplemental[extra]+=1
                apply_compact(screens,name,shelf,lv,lane,t["profile"],screen)
                uncertainty.append(float(t["weight"])*se)
                for dest,v in zip(groups,nums,strict=True):dest.append(float(t["weight"])*v)
            deltas=[abs(fsum(group)-q[field]) for group,field in zip(groups,COLUMNS,strict=True)]
            max_diff=max(max_diff,*deltas)
            if any(deltas):raise ValueError(("unrounded fixed input does not reconstruct authoritative cell",name,shelf,lv,lane,deltas))
            errors.append((cell,fsum(uncertainty),q["proof"]))
        from .graph_audit import audit
        graph=audit(root,db,ed,expected)
    named=check_named(root)
    if deep and write_changes:
        from .ex_screen import save
        save(root,screens,ed)
        from .uncertainty import save as save_errors
        save_errors(root,ed,errors)
    rules=source_manifest(root)
    if deep:
        supported={r["supplemental"] for r in json.loads(Path(__file__).with_name("bloodied-attack-controls.json").read_bytes())}
        if set(supplemental)-supported:raise ValueError(("unverified source-specific kernels",sorted(set(supplemental)-supported)))
    out=root/"damage-personal-changes.csv.gz"
    if write_changes:
        part=out.with_suffix(".new")
        import csv,io
        with part.open("wb") as raw,gzip.GzipFile(fileobj=raw,mode="wb",mtime=0,filename="") as compressed,io.TextIOWrapper(compressed,encoding="utf8",newline="") as writer:
            w=csv.writer(writer);w.writerow(("identity","shelf","actual_level","lane","old_N","new_N","old_own","new_own","previous_receipt","current_receipt"));w.writerows(changes)
        os.replace(part,out)
    elif out.is_file():
        import csv
        with gzip.open(out,"rt",encoding="utf8",newline="") as stream:
            observed=csv.reader(stream);next(observed)
            if list(observed)!=[[str(x) for x in line] for line in changes]:raise ValueError("published personal changes do not match the current source rows")
    report={"edition":ed,"complete":bool(deep and named["complete"] and graph["complete"]),"class_complete":bool(deep and graph["complete"]),
        "full_numeric_grid":True,"all_fixed_numerically_cross_checked":deep,
        "ranked_identities":len(public),"expected_cells":total,"signed_cells":total,"fixed_terms":fixed,"scope_by_method_and_shelf":by_role,"ordered_unrounded_sha256":digest_rows.hexdigest(),
        "max_numeric_difference_pp":max_diff if deep else None,"personal_change_count":len(changes),"personal_changes":out.name,
        "expected_fixed_career_lanes":census['fixed_career_lanes'],"fixed_source_choice_weights_cross_checked":True,
        "personal_changes_sha256":file_sha(out) if out.is_file() else None,"named":named,"action_sources":graph,
        "stage_lane_screens":len(screens) if deep else None,"raw_screen_crossings":sum(bool(v["count"]) for v in screens.values()) if deep else None,
        "source_specific_physics_fixed_terms":dict(supplemental) if deep else None,
        "distinct_verified_physical_by_screen":len(unique) if deep else None,
        "source_manifest":rules,"unresolved_receipts":quarantined}
    if report["class_complete"] and write_changes:
        from .handoff import atomic
        from .rollups import make
        from .matching import save
        report['same_class_damage_receipts']=save(root,ed,matching)
        individual={k:v for k,v in report.items() if k!="named"};individual["complete"]=True
        individual["tier_views"]=make(root,ed,include_named=False,basis=digest((report["ordered_unrounded_sha256"],rules)))
        with closing(connection(root/"damage.sqlite3",write=True)) as marker,marker:
            set_meta(marker,"authoritative_class_edition",ed)
        atomic(root/"damage-class-ready.json",json.dumps(individual,ensure_ascii=False,indent=2).encode())
    previous=root/"damage-manifest.json"
    if not deep and previous.is_file():
        sealed=json.loads(previous.read_text("utf8"))
        if (sealed.get("complete") is True and sealed.get("all_fixed_numerically_cross_checked") is True
                and sealed.get("edition")==ed and sealed.get("ordered_unrounded_sha256")==report["ordered_unrounded_sha256"]
                and sealed["named"].get("ordered_sha256")==named.get("ordered_sha256") and named["complete"] and graph["complete"]
                and sealed.get("personal_changes_sha256")==report["personal_changes_sha256"]):
            report.update(complete=True,class_complete=True,reused_previous_deep_verification=True)
    elif not deep and (root/"damage-class-ready.json").is_file():
        earlier=json.loads((root/"damage-class-ready.json").read_bytes());views=earlier.get("tier_views",{})
        if (earlier.get("complete") and graph["complete"] and earlier.get("all_fixed_numerically_cross_checked")
                and earlier.get("edition")==ed and earlier.get("ordered_unrounded_sha256")==report["ordered_unrounded_sha256"]
                and views.get("file")=="damage-class-tiers.sqlite3" and views.get("sha256")==file_sha(root/views["file"])):
            report.update(class_complete=True,reused_previous_deep_verification=True,tier_views=views)
    return report

def source_manifest(root):
    from .witnesses import NAME
    with closing(connection(root/NAME)) as db:
        source=unpack(db.execute("SELECT v FROM verified_input WHERE k='rules_and_XMM'").fetchone()[0])
    written=("damage-score-reference.json","public-scope.csv","damage-acceptance.json","damage-au-magen-source.json","damage-geometry-controls.json","damage-geometry-ready.json",
             "damage-intervention-controls.json","damage-printed-choice-priors.json","damage-printed-attack-checks.json",
             "damage-bonus-action-checks.json","damage-biomancy-observed.json","damage-named-defender.json","damage-battle-smith-delta.json","damage-menu-sharing.json","damage-peer-dice.json","damage-profile-census.json","damage-spellslinger-books.json")
    missing=[n for n in written if not (root/n).is_file()]
    if missing:raise NeedsReplay(("required numerical controls missing",missing))
    written+=tuple(n for n in ('damage-graph-writer-controls.json','damage-sqlite-writer-recovery.json','damage-reconstructed-current-menus.json',
                               'damage-resumed-source-controls.json','damage-independent-builds-ready.json') if (root/n).is_file())
    from .printed_choices import observed_windows
    exposure=observed_windows(root)
    from .cross_host import confirmations
    routed=confirmations(root)
    from .pause_takeover import manifest as stopped_host
    pause,_=stopped_host(root)
    if pause:
        routed['pc_frozen_checkpoint_and_flow_continuation']={'cut':pause['cut'],'handoff_sha256':pause['sha256'],
            'physical_source_files':pause['sources'],'affected_levels':len(pause['cases']),
            'already_paid_fixed_rows_in_these_levels':sum(len(r['frozen_fixed']) for r in pause['cases']),
            'formerly_pc_unresolved_lanes':sum(6-len(r['frozen_completed_lanes']) for r in pause['cases'])}
    from .resumed import state as resume_state
    from .resumed_evidence import covers,NOTE as new_sources
    resumed,_=resume_state(root)
    if resumed:
        if not covers(root):raise NeedsReplay('the freshly resumed Windows source graphs are still transferring')
        stamp=root/new_sources
        routed['independent_resumed_windows_epoch']={'declaration':resumed['sha256'],'frozen_predecessor':resumed['prior_manifest'],
            'new_source_receipt_sha256':file_sha(stamp) if stamp.is_file() else None}
    if not routed['complete']:raise NeedsReplay(('waiting for the independently returned transferred levels',routed['pending']))
    if routed['assignments']:
        from .cross_host import qualification
        from .transfer_sources import FILE as host_sources
        routed['two_host_controls_sha256']=qualification(root)
        routed['unrounded_return_file']='damage-cross-host-returns.json'
        routed['unrounded_return_sha256']=file_sha(root/routed['unrounded_return_file'])
        routed['executed_source_file']=host_sources;routed['executed_source_sha256']=file_sha(root/host_sources)
    return {"data_revision":source["current"],"previous_data_revision":source["previous"],
            "standard_monsters_sha256":source["targets_sha256"],"canonical_dice":source["dice"],
            "base_rules":source["rules"],"opportunity_policy":source["funding_policy"],
            "control_files":{n:file_sha(root/n) for n in written},"independent_capsule_field_exposure":exposure["observed"],"supplemental_compute_assignment":routed,
            "numeric_rules_and_verified_accelerators":{p.name:file_sha(p) for p in sorted(Path(__file__).parent.glob("*.json"))},
            "units":{"n":"常规本人预算可归因削血，目标总生命值的百分点","own":"额外本人预算可归因削血，目标总生命值的百分点",
                     "central":"实际部署、固定配法、本人和外援资源均已付的总削血百分点","unit":"central中由部署或受授行动者造成的百分点",
                     "seat":"相对同一替补席的净增百分点，伤害的20个岗位坐标在综合模型共占0.10"},
            "tier_rule":"只平均该出版物实际开放的等级。DPR-v2.3显示档线；具名破界任务的成功率与常规阶段分开。综合计分读取未舍入的个人两窗。",
            "rule_modules":{f.name:file_sha(f) for f in sorted(Path(__file__).parent.glob("*.py")) if f.name not in ("pc_rotate.py","pc_assist.py","flowservice.py","elastic.py","lease_priority.py")}}

def verify_named_payload(menu,measurement,physics,payload_hash,observation):
    stored=unpack(observation['body'])
    if (observation['physics']!=physics or digest(stored)!=payload_hash or
            digest((menu,observation['rules'],physics,stored))!=measurement):
        raise ValueError(('named manuscript payload differs from its signed physical evaluation',menu,measurement))


def check_named(root):
    from .named_cards import PERSONAL_ARCHIVE
    from .named_engine import RESULTS
    if not (root/PERSONAL_ARCHIVE).is_file() or not (root/RESULTS).is_file():return {"complete":False,"missing":"manuscript cards or physical results"}
    with closing(connection(root/PERSONAL_ARCHIVE)) as cards,closing(connection(root/RESULTS)) as db:
        expected={(k,v,lv,lane):proof for k,v,lv,proof in cards.execute("SELECT id,variant,level,proof FROM build") for lane in LANES}
        got=set();h=hashlib.sha256();numbers=hashlib.sha256();menus={}
        for r in db.execute("SELECT * FROM lane ORDER BY identity,variant,level,lane"):
            key=(r["identity"],r["variant"],r["level"],r["lane"])
            if key not in expected:raise ValueError(("unexpected named manuscript",key))
            if r["source_card"]!=expected[key]:continue
            from .named_defender import current
            if not current(db,*key,r["source_card"],r["result"]):continue
            v=unpack(r["payload"])
            vals=tuple(v[view][attr] for attr in ('attributed','pct','unitAttributed') for view in ('N','own'))
            vals+=tuple(v[col] for col in ('base','unit','scarce','rich'))
            if any(not isfinite(x) or not -1e-8<=x<=100+1e-8 for x in vals):
                raise ValueError(('invalid named effective percentage',key))
            if v["unit"]>v["base"]+1e-8 or any(v[view]['unitAttributed']>v[view]['attributed']+1e-8 for view in ('N','own')):
                raise ValueError(("named deployment",key))
            h.update((digest((*key,r["source_card"],r["menu"],r["result"],r["physical"],v["base"],v["N"]["attributed"],v["own"]["attributed"]))+"\n").encode())
            numbers.update((digest((*key,*vals))+'\n').encode())
            physical=(r['physical'],digest(v));pair=(r['menu'],r['result'])
            if menus.setdefault(pair,physical)!=physical:raise ValueError(('one named evaluation has two payloads',pair))
            got.add(key)
        unresolved=set(menus)
        if got==expected.keys():
            from .graph import catalog_files
            for f in catalog_files((root,)):
                if not unresolved:break
                with closing(connection(f)) as source:
                    found=set()
                    for pair in unresolved:
                        row=source.execute('SELECT rules,physics,body FROM evaluation WHERE menu=? AND measurement_key=?',pair).fetchone()
                        if row is None:continue
                        verify_named_payload(*pair,*menus[pair],row)
                        found.add(pair)
                    unresolved.difference_update(found)
        return {"complete":got==expected.keys() and not unresolved,"works":len({k[0] for k in expected}),"careers":len({k[:2] for k in expected}),
                "eligible_levels":len({k[:3] for k in expected}),"expected":len(expected),"accepted":len(got),
                "unresolved_action_menus":len(unresolved) if got==expected.keys() else None,
                "named_controls":db.execute("SELECT count(*) FROM ex").fetchone()[0],"ordered_sha256":h.hexdigest(),
                "unrounded_columns":list(COLUMNS),"unrounded_values":len(got)*len(COLUMNS),
                "ordered_unrounded_sha256":numbers.hexdigest(),"all_contents_match_physical_graph":got==expected.keys() and not unresolved}

def activate(root,report):
    if not report.get("complete"):raise NeedsReplay(("numeric edition is not complete",report))
    root=Path(root);ed=report["edition"]
    if not report.get("personal_changes_sha256"):raise ValueError("write the verified changed-personal ledger before activating the edition")
    from .rollups import make
    report={**report,"tier_views":make(root,ed,include_named=True,basis=digest((report["ordered_unrounded_sha256"],report["source_manifest"])))}
    with closing(connection(root/"damage.sqlite3",write=True)) as db:
        with db:
            old=get_meta(db,"authoritative_dpr_edition")
            if old and old!=ed:raise ValueError(("different active release",old,ed))
            set_meta(db,"authoritative_dpr_edition",ed)
    name=root/"damage-manifest.json";temp=name.with_suffix(".writing")
    temp.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n","utf8");os.replace(temp,name)
    return report
