"""Final expanded DPR only after all SCC external/staff opportunities and baseline personal values join."""
from collections import Counter,defaultdict
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path
import shutil
import sqlite3
from tempfile import NamedTemporaryFile
from extension_damage import WORK,code_stamp
from extension_damage_sources import HERE,ROOT,subjects,book_cases,SHELF_NAMES
from extension_damage_kernel import NUMERIC_VERSION,program as original_kernel
from extension_damage_publish import publish,writer,physical_writer,FIX,DETAIL,FIELDS,LEVEL,sha,dump,source_book_hashes
from extension_damage_checks_publish import validate
from extension_damage_checks_ceiling import audit
from dpr.resource_matrix.scoring import VIEWS,DPR_SCALE_VERSION
from dpr.resource_matrix.model import TIER_LEVELS
from official_damage_atomic import replace
from official_damage_export import save
from official_damage_barbs_extension import combined,revision as overlay
from official_damage_barbs_extension_publish import emit
from official_damage_barbs_inputs import SCRATCH,OUT,rows,key_digest
from official_damage_barbs_publish import load
from official_damage_barbs_parent import asset

def copy(a,b):
    with a.open("rb") as src,NamedTemporaryFile(dir=b.parent,delete=False) as dest:
        shutil.copyfileobj(src,dest,length=1024**2);p=Path(dest.name)
    replace(p,b)

def finalize():
    from official_apothecary_dpr import amend,edition as formula_edition
    from official_dpr_party_policies import apply,policy,publish_evidence
    prefix="extension-damage-";ready=prefix+"ready-";tag=overlay()
    ss=subjects();folder=SCRATCH/("extension-full-"+tag[:16]);files={p.name:p for p in folder.glob("*.json.gz")}
    missing=[(k,l) for k,s in ss.items() for l in range(1,s.limit+1) if key_digest(k)[:18]+f"-{l}.json.gz" not in files]
    if missing:raise RuntimeError(("仍需SCC的真实伙伴/法杖投影；现有基础签出继续保持ready",len(missing),missing[:6]))
    publish(pre_scc=True);emit(complete=True)
    from extension_damage_checks_formula_budget import publish as formula_budget
    formula_budget(require_scc=True)
    fixed0={}
    for r in rows(HERE/(ready+"profiles.csv.gz")):
        fixed0[r["身份"],r["书架"],int(r["等级"]),r["lane"],r["固定配置"]]=(float(r["份额"]),r["候选与机会指纹"],r["当级原文SHA256"])
    personal={};csv.field_size_limit(2**30)
    for part in rows(HERE/(ready+"opportunity-parts.csv")):
        for r in rows(HERE/part["物理文件"]):
            v=json.loads(r["全部机会、部署状态、来源归属、选路及标准误的原始JSON"])
            personal[r["候选与机会指纹"]]=(v["N"],v["own"])
    seen=set();proofs=defaultdict(list);written_parts=[];counts=Counter()
    with writer(prefix+"profiles.csv.gz",(*FIX,*(n+label for n in VIEWS for _,label in FIELDS))) as fixed,physical_writer(prefix,written_parts) as detail:
        for k,s in sorted(ss.items()):
            for lv in range(1,s.limit+1):
                d=load(files[key_digest(k)[:18]+f"-{lv}.json.gz"])
                if (d["who"],d["level"],d["rules"])!=(k,lv,tag):raise ValueError((k,lv,"扩展SCC源签名"))
                d=amend(d,'scc',complete=True)
                d=apply(d,'expanded',complete=True)
                for rel,card,w,lane,h in d["records"]:
                    shelf=SHELF_NAMES[rel];idx=k,shelf,lv,lane,card
                    if idx not in fixed0 or w!=fixed0[idx][0]:raise ValueError(("固定角色及注册份额不同",idx))
                    _,prev,source=fixed0[idx];v=d["values"][h];n,o=personal[prev]
                    adjusted={**v,"N":n,"own":o};new_h=key_digest([h,prev,"SCC only in external/staff projections"])
                    for name,old in (("N",n),("own",o)):
                        if any(not math.isclose(v[name][f],old[f],rel_tol=1.e-12,abs_tol=2.e-9) for f in ("attributed","pct")):
                            raise ValueError(("不具外援/装备的本人分栏不同",idx,name))
                    if new_h not in seen:detail((new_h,dump(adjusted)));seen.add(new_h)
                    fixed((k,shelf,lv,lane,card,w,new_h,source,n["attributed"],o["attributed"],v["base"],v["unit"],v["scarce"],v["rich"],
                           *(adjusted[view][f] for view in VIEWS for f,_ in FIELDS)))
                    proofs[k,shelf,lv,lane].append((card,w,new_h));counts["fixed_lanes"]+=1
    save(prefix+"opportunity-parts.csv",("物理文件","不同候选与机会任务数","压缩字节"),written_parts)
    copy(HERE/(ready+"fixed-cards.csv.gz"),HERE/(prefix+"fixed-cards.csv.gz"))
    levels=[];hashes=defaultdict(list);header=None
    for r in rows(OUT/"extension-barbs-dpr-levels.csv.gz"):
        header=tuple(r);k,s,lv,l=r["身份"],r["书架"],int(r["等级"]),r["lane"]
        r["物理与选择签名"]=key_digest(sorted(proofs[k,s,lv,l]))
        hashes[k,s,int(r["Tier"]),l].append((lv,r["物理与选择签名"]));levels.append(r)
    save(prefix+"levels.csv.gz",header,([r[h] for h in header] for r in levels))
    tiers=[]
    for r in rows(OUT/"extension-barbs-dpr-tiers.csv.gz"):
        r["物理与选择签名"]=key_digest(sorted(hashes[r["身份"],r["书架"],int(r["Tier"]),r["lane"]]))
        tiers.append(r)
    save(prefix+"tiers.csv",header,([r[h] for h in header] for r in tiers))
    from official_damage_personal_release import extended as independent_personal
    from decimal import Decimal
    personal_release=independent_personal()
    if not personal_release['complete'] or personal_release['rows']!=14640:raise ValueError('完整资源不能缺失独立的本人终签')
    personal_rows={(r['身份'],r['书架'],int(r['等级']),r['lane']):r for r in rows(OUT/personal_release['file'])}
    for r in levels:
        k=r['身份'],r['书架'],int(r['等级']),r['lane'];p=personal_rows.pop(k)
        checked=('N可归因%','own可归因%','N有效%','own有效%')
        if any(Decimal(str(r[field]))!=Decimal(p[field]) for field in checked):raise ValueError(('独立个人终签与全机会的原数不等',k))
    if personal_rows:raise ValueError('仍有额外个人格')
    for name in (personal_release['file'],'extension-damage-personal-run.json','extension-damage-personal-controls.csv.gz'):
        copy(OUT/name,HERE/name)
    valid=validate(prefix);ex=audit(prefix);party_proofs=publish_evidence('expanded',HERE/(prefix+'party-policy.csv.gz'))
    required=("levels.csv.gz","tiers.csv","profiles.csv.gz","opportunity-parts.csv","fixed-cards.csv.gz",
              "kernel-controls.csv","official-scorer-controls.csv","named-tests.csv","rule-inventory.csv.gz","barbs-seats.csv",
              "input-revisions.json","ambuscade-opening.csv","warlord-help.csv","warlord-weapons.csv","validation.json","method.md",
              "raw-screen.csv.gz","ceilings.csv","formula-budget.csv","formula-choice-profiles.csv.gz",'personal-levels.csv.gz','personal-run.json','personal-controls.csv.gz','party-policy.csv.gz')
    paths=[HERE/(prefix+n) for n in required]+[HERE/r[0] for r in written_parts]
    doc={"complete":True,"status":"153身份官方同口径的SCC支援与附法杖已计入；个人N/own与真实固定资格逐格等价",
         "rules":key_digest([tag,formula_edition(),policy()]),"base_and_scc_rules":tag,"optional_formula_rules":formula_edition(),"party_policy_rules":policy(),"dice":combined()[1],"previous_physical":{"rules":code_stamp(),"dice":original_kernel()[1]},
         "official_parent_sha256":sha(asset("dpr-run.json")),"officialDice":NUMERIC_VERSION,"rank_scale":DPR_SCALE_VERSION,
         "seed":7313621,"coarse_samples":256,"final_samples":8192,"counts":valid,"rawEXScreened":ex,
         "sourceBooks":source_book_hashes(ss),"formula_source_sha256":sha(HERE/'official_apothecary_dpr.py'),
         "independent_personal_rows":personal_release['rows'],"independent_personal_sha256":personal_release['sha256'],
         "party_policy_comparison":party_proofs,
         "opportunityParts":[r[0] for r in written_parts],"sha256":{p.name:sha(p) for p in paths}}
    with NamedTemporaryFile(dir=HERE,delete=False,encoding="utf8",mode="w") as f:
        f.write(json.dumps(doc,ensure_ascii=False,indent=2)+"\n");temp=Path(f.name)
    replace(temp,HERE/(prefix+"run.json"))
    print("正式扩展SCC-DPR",len(levels),len(tiers),flush=True)
    return len(levels),len(tiers)
if __name__=="__main__":finalize()
