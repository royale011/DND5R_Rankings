"""Persist the measured configurations and screen raw HP without conflating it with an EX ruling."""
from official_damage_atomic import replace
import csv
import gzip
import hashlib
import io
import json
import os
import subprocess
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile
from official_damage import CACHE,HERE,ROOT
from official_damage_export import HISTORY,save
from dpr.resource_matrix.model import CASES,LANES,CN
from dpr.resource_matrix.scoring import VIEWS
from dpr.resource_matrix.subclasses.adoption import probabilities
from dpr.resource_matrix.subclasses.catalog import catalog,SUPERSEDED
from dpr.resource_matrix.subclasses.report import label
from dpr.resource_matrix.subclasses.deployment_ex import screen_rows,COLUMNS
from dpr.published_names import visible

def findings(level_rows,tiers,counts):
    from collections import Counter
    ready={(r[0],r[5],r[8]):r for r in tiers}
    previous=[r for r in tiers if r[17]]
    different=[r for r in previous if abs(r[16])>1e-9]
    changed=[r for r in previous if r[10]!=r[17]]
    def cell(r):return f"{r[10]}（{r[9]:.3f}%）"
    lines=["# 本批官方 DPR 数值", "",
        f"13 个基础职业、135 个第一方子职、3 个荒洲对照及 2 个构筑共 {counts['identities']} 个身份。保留 {len(level_rows):,} 个逐级分项、{len(tiers):,} 个阶段分项。与已有同身份、同阶段的实表逐格比较，{len(different):,} 格实值发生超过十亿分之一个百分点的变化，{len(changed):,} 格改变字母。新入的哀恸骑士另列。完整削血和仅允许本职追加支出的投影各自查表。[全部阶段](dpr-tiers.csv) · [带 N/own 的逐级实值](dpr-levels.csv.gz) · [变动逐格](dpr-changes.csv)","",
        "## 四个本职的近距范围","","| 本职 | T1 | T2 | T3 | T4 |","|---|---:|---:|---:|---:|"]
    for c in ("Barbarian","Fighter","Paladin","Ranger"):
        lines.append("| "+CASES[c]+" | "+" | ".join(cell(ready[c,t,"close_aoe"]) for t in range(1,5))+" |")
    lines+=["","横扫先要求已选并携带合格武器，再判断实际两敌几何，首击和对第二人的额外攻击分别掷骰。原始合计记录两次实际命中。范围分项只计放弃同一攻击动作后实际多造成的伤害。能实际把近战攻击送到二十尺的个别子职还要与六十尺后备一起折算。[武器、站位和例外](dpr-cleave.md)","","## 哀恸骑士","","| Tier | "+" | ".join(CN[l] for l in LANES)+" |","|---|"+":---:|"*6]
    sid="Fighter/Sorrow Knight/DnDBeyondDrops"
    for t in range(1,5):lines.append("| T"+str(t)+" | "+" | ".join(cell(ready[sid,t,l]) for l in LANES)+" |")
    lines+=["","绝望打击消耗命中后的实际骰池。可怖面相占回气与附赠，能在同一轮接武器攻击。已被施加惧意的一人和其他目标分别处理豁免。20 级保留战士对近身泰拉斯奎的条件 EX，具体装具下的当轮击杀率为 89.08%。[逐级与战士配对](dpr-sorrow-levels.csv.gz)","","## 原有身份的阶段变化","","| Tier | 实值变化格 | 换档格 |","|---|---:|---:|"]
    for t in range(1,5):lines.append(f"| T{t} | {sum(r[5]==t for r in different)} | {sum(r[5]==t for r in changed)} |")
    lines+=["","| 身份 | Tier | 分项 | 原档及削血 | 本批档及削血 | 差值 pp |","|---|---|---|---:|---:|---:|"]
    seen=set()
    for rows in (sorted(different,key=lambda r:-r[16]),sorted(different,key=lambda r:r[16])):
        n=0
        for r in rows:
            group=r[0].split("/")[0],r[8]
            if group in seen:continue
            seen.add(group);n+=1
            lines.append(f"| {r[2]} · {r[3]} | T{r[5]} | {r[7]} | {r[17]}（{float(r[15]):.3f}%） | {cell(r)} | {r[16]:+.3f} |")
            if n==4:break
    lines+=["","同一职业、同一分项各举一个例子，供查看数值变化较大的来源。比较前已移出 XGE 的旧天界宗主与 SCAG 的旧紫龙骑士，FRHoF 的剑咏者为现役版本。[固定配置实测](dpr-measured-profiles.csv.gz) · [部署与阵形](dpr-formation-profiles.csv.gz)","","## 反事实与复核","",
        f"神圣新星留存五个身份的 600 个逐级开关对照，另有十三个本职的取得时间和两场位预算。数值可从 {counts['fixed_profiles']:,} 个部署平均后的固定配置分项复算，每阶段再取该阶各实测等级的等权平均。对同一张角色卡调整选取份额时，可直接重加权。[神圣新星两种机会](dpr-nova-off-levels.csv.gz) · [来源与预算](dpr-nova-access.csv) · [校验和](dpr-run.json)","",
        f"本批新增 {counts['new_screen_rows']} 个达到原始伤害送验线的记录，固定配置与逐部署的送验各自保留。已有身份新增 {counts['new_general_screen_cells']} 个部署平均后过线的分项，逐项列出达线投影与它实际用到的物品。阶段 EX 还要看同一具名任务的击杀或清场概率。电魔卫军团另验了三名大法师的先攻、散开与掩护。[新增送验及本职对照](dpr-ex-new-screens.csv) · [已有身份的新增路线机会界](dpr-ex-new-bounds.csv) · [全部送验](dpr-ex-screens.csv) · [魔卫阵列](dpr-magen-host.csv) · [本批规则及适用条件](dpr-source-audit.md)"]
    (HERE/"dpr-findings.md").write_text("\n".join(lines)+"\n",encoding="utf8")

@contextmanager
def packed(name,head):
    fp=NamedTemporaryFile(dir=HERE,delete=False);tmp=Path(fp.name)
    try:
        with fp,gzip.GzipFile(filename="",fileobj=fp,mode="wb",mtime=0,compresslevel=4) as z:
            with io.TextIOWrapper(z,encoding="utf-8-sig",newline="") as out:
                w=csv.writer(out,lineterminator="\n");w.writerow(head);yield w
        replace(tmp,HERE/name)
    finally:tmp.unlink(missing_ok=True)

def write(folders,level_rows,tier_rows):
    from official_damage_sorrow import ID,directory as sorrow
    from official_damage_egw import IDS,directory as egw
    from official_damage_retention import changes,combine
    from official_damage_signatures import calculation_rules,fixed_inputs
    from official_damage_element_decisions import repeats as check_elemental,collect as save_elemental
    active=json.loads((CACHE/"active-run.json").read_text("utf8"))
    for level in range(10,21):check_elemental(level,active)
    save_elemental(active)
    specs={s.key:s for s in catalog()};ek=next(s.key for s in specs.values() if s.name=="Eldritch Knight")
    pviews=tuple(VIEWS);dviews=("N","own","A","Xt","sacrifice")
    profile="dpr-measured-profiles.csv.gz";deployment="dpr-formation-profiles.csv.gz"
    ph=["身份","等级","分项","配置","固定选择代码","中央权重","条件未舍入%","本体贡献%","部署贡献%","无额外部署%",
        "稀少%","丰富%","N有效%","own有效%","非零部署场况数","测算底盘","候选成本与部署SHA256","补入既有支援动作"]
    dh=["身份","等级","分项","固定构筑","固定选择代码","注册份额","部署条件","中央出现率","稀少出现率","丰富出现率","极限出现率","条件未舍入%","本体贡献%","部署贡献%"]
    ph.extend(n+f for n in pviews for f in ("原始DPR","有效DPR","可归因%","路线"))
    dh.extend(n+f for n in dviews for f in ("本体原始HP","部署原始HP","本体有效HP","部署有效HP","可归因%","路线"))
    pc=dc=0
    with packed(profile,ph) as pw,packed(deployment,dh) as dw:
        for cls in CASES:
            for lv in range(1,21):
                raw=json.loads((folders[cls]/f"{cls}-{lv}-all.json").read_text("utf8"))
                if cls=="Fighter":raw[ID]=json.loads((sorrow()/f"Fighter-{lv}-filtered.json").read_text("utf8"))[ID]
                if cls=="Wizard":
                    job=json.loads((egw("tags")/f"Wizard-{lv}-filtered.json").read_text("utf8"));raw.update({k:job[k] for k in IDS})
                if cls=="EldritchKnight":raw[ek]=raw[cls]
                corrections=changes(cls,lv,active);raw=combine(raw,corrections);signed=fixed_inputs(cls,lv,active)
                for key,sheets in raw.items():
                    if key in SUPERSEDED:continue
                    spec=specs.get(key)
                    for code,w in probabilities(cls,lv,spec).items():
                        title=label(code,cls,spec,lv)
                        for lane,table in sheets[code].items():
                            if lane not in LANES:continue
                            body=table["base"]-table["unit"]
                            conditions=[(name,v) for name,v in table.get("deployments",{}).items() if any(v["weights"].values())]
                            paid=lane in corrections.get(key,{}).get(code,{})
                            pw.writerow((key,lv,CN[lane],title,code,w,table["base"],body,table["unit"],table["noLongPrep"],
                                table["scarce"],table["rich"],table["N"]["pct"],table["own"]["pct"],len(conditions),
                                cls,signed[key][code][lane],int(paid),
                                *(visible(table[n][f]) for n in pviews for f in ("raw","damage","attributed","route"))));pc+=1
                            for name,v in conditions:
                                mass=v["weights"]
                                cells=[]
                                for n in dviews:
                                    x=v[n];cells.extend((x["raw"]-x["unitRaw"],x["unitRaw"],x["damage"]-x["unitDamage"],
                                                       x["unitDamage"],x["attributed"],visible(x["route"])))
                                dw.writerow((key,lv,CN[lane],title,code,w,name,*(mass[n] for n in ("base","scarce","rich","extreme")),
                                             v["base"],v["base"]-v["unit"],v["unit"],*cells));dc+=1
    proofs=[*screen_rows(HERE/profile),*screen_rows(HERE/deployment,deployment=True)]
    save("dpr-ex-screens.csv",COLUMNS,([r.get(k,"") for k in COLUMNS] for r in proofs))
    def screen_key(r):return r["记录"],r["身份"],str(r["Tier"]),r["分项"]
    with (HISTORY/"deployment-ex.csv").open(encoding="utf-8-sig",newline="") as stream:
        previous={screen_key(r) for r in csv.DictReader(stream)}
    new_screens=[r for r in proofs if screen_key(r) not in previous]
    additions=[]
    for r in new_screens:
        kind,identity,t,l=screen_key(r)
        parent=(kind,identity.split("/")[0],t,l)
        source="同项本职已触线" if identity!=parent[1] and parent in previous else "原表无对应送验项"
        additions.append((source,*(r.get(k,"") for k in COLUMNS)))
    save("dpr-ex-new-screens.csv",("与旧表及本职的关系",*COLUMNS),additions)
    from official_damage_screen_audit import run as audit_new_screens
    with (HERE/profile).open("rb") as stream:profile_sha=hashlib.file_digest(stream,"sha256").hexdigest()
    bounds=audit_new_screens(profile_sha)
    counts=dict(identities=len(level_rows)//120,levels=len(level_rows),tiers=len(tier_rows),
        fixed_profiles=pc,formation_profiles=dc,raw_screen_rows=len(proofs),new_screen_rows=len(additions),new_general_screen_cells=len(bounds),
        seed=7313621,coarse_samples=256,final_samples=8192)
    official=json.loads((CACHE/"active-run.json").read_text("utf8"))
    from dpr.resource_matrix.scoring import DPR_SCALE_VERSION
    counts.update(rules=official["rules"],dice=official["dice"],rank_scale=DPR_SCALE_VERSION,
                  fixed_input_rule_sha256=calculation_rules())
    counts["submodules"]={name:subprocess.run(["git","-C",str(ROOT/name),"rev-parse","HEAD"],capture_output=True,
        text=True,check=True).stdout.strip() for name in ("5etools-src","5etools-homebrew","DND5e_chm")}
    files=["dpr-levels.csv.gz","dpr-tiers.csv","dpr-changes.csv",profile,deployment,"dpr-ex-screens.csv","dpr-ex-new-screens.csv","dpr-ex-new-bounds.csv",
           "dpr-nova-off-levels.csv.gz","dpr-nova-counterfactual.csv","dpr-nova-access.csv","dpr-retained-actions.csv",
           "dpr-egw-book-readings.csv","dpr-egw-preparation-choices.csv","dpr-sorrow-conditional-ex.csv",
           "dpr-sorrow-levels.csv.gz","dpr-sorrow-tiers.csv"]
    files.extend(n for n in ("dpr-source-audit.md","dpr-cleave.md","dpr-cleave-witness.csv","dpr-source-options.csv","dpr-magen-host.csv","dpr-conditional-resources.csv",
                              "dpr-jim-cme.csv","dpr-jim-actual-choices.csv","dpr-jim-ek.csv","dpr-fast-validation.csv",
                              "dpr-verified-numeric-reuse.csv","dpr-elemental-profile-reuse.csv","dpr-elemental-dice-reuse.csv",
                              "dpr-elemental-current-decisions.csv",
                              "dpr-personal-group-validation.csv") if (HERE/n).is_file())
    hashes={}
    for n in files:
        with (HERE/n).open("rb") as source:hashes[n]=hashlib.file_digest(source,"sha256").hexdigest()
    counts["sha256"]=hashes
    from official_damage_verify import run as verify
    counts["checks"]=verify()
    findings(level_rows,tier_rows,counts)
    with (HERE/"dpr-findings.md").open("rb") as source:hashes["dpr-findings.md"]=hashlib.file_digest(source,"sha256").hexdigest()
    with NamedTemporaryFile(dir=HERE,delete=False,mode="w",encoding="utf8") as fp:
        json.dump(counts,fp,indent=2,ensure_ascii=False);fp.write("\n");tmp=Path(fp.name)
    from official_damage_signatures import lookup,MEASURES
    witness=lookup(tmp,"Barbarian",1,"ordinary","close_sustained")
    if not all(k in witness for k in MEASURES):raise ValueError(("发布的固定配置无法查回",witness))
    with (HERE/"dpr-retained-actions.csv").open(encoding="utf-8-sig",newline="") as fp:
        correction=next(csv.DictReader(fp),None)
    if correction:
        gated=lookup(tmp,correction["身份"],int(correction["等级"]),correction["固定代码"],correction["lane"])
        if any(k in gated for k in MEASURES):raise ValueError(("需另核的支援配置被直接复用",gated))
    counts["checks"]["从正式文件重新建立指纹索引"]="普通配置八项直接查回，需复核支援的配置单独处理"
    tmp.write_text(json.dumps(counts,indent=2,ensure_ascii=False)+"\n",encoding="utf8")
    replace(tmp,HERE/"dpr-run.json")
    print("条件结果",pc,dc,"原始输出送验",len(proofs),flush=True)

