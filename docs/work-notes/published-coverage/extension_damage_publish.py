"""Stream signed portfolios, preserve all opportunity projections, then independently reweight."""
from collections import Counter,defaultdict
from contextlib import ExitStack,contextmanager
from functools import lru_cache
from pathlib import Path
from statistics import fmean
from tempfile import NamedTemporaryFile
import csv
import gzip
import hashlib
import io
import json
import math
from extension_damage import WORK,code_stamp,revision,subjects,HERE,LANES,CN,TIER_LEVELS,grade
from extension_damage_kernel import NUMERIC_VERSION
from extension_damage_sources import book_cases,SHELF_NAMES
from dpr.resource_matrix.scoring import VIEWS,DPR_SCALE_VERSION
from official_damage_atomic import replace
from official_damage_export import save

LEVEL=("身份","书架","计算身份","本职","等级","Tier","分项","lane","N可归因%","own可归因%","查档用未舍入%","DPR评级",
       "本体加权有效%","部署加权有效%","稀少%","丰富%","N有效%","own有效%","固定配置数","物理与选择签名","条件EX见证","抽样标准误保守界pp","上下两倍误差所及档位")
FIX=("身份","书架","等级","lane","固定配置","份额","候选与机会指纹","当级原文SHA256","N可归因%","own可归因%","查档用未舍入%","部署加权有效%","稀少%","丰富%")
CHOICE=("身份","书架","等级","固定配置","份额","当级原文SHA256","生涯","已备及天生法术","常规环位","长休独立高等配方","已学理论","所持武器","316已购专长","单卡六属性")
DETAIL=("候选与机会指纹","全部机会、部署状态、来源归属、选路及标准误的原始JSON")
FIELDS=(("raw","原始DPR"),("damage","有效DPR"),("attributed","可归因%"),("unitAttributed","部署归因%"),("route","路线"))


def dump(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)


def book_key(key,book):
    if book==2:
        from valda_selective import KEY,SELECT
        if key!=KEY:raise ValueError(('无此单换书架',key))
        return SELECT
    from extension_damage_sources import book_key as source_key
    return source_key(key,book)


def sha(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        while chunk:=f.read(1024*1024):h.update(chunk)
    return h.hexdigest()


def source_book_hashes(roster):
    from extension_damage_sources import ROOT,shelves
    from books import archive
    roots={s.path for s in roster.values()}
    for book in {b for s in roster.values() for b in shelves(s,True)}:
        for _,location in archive()[0].get(book,{}).values():
            if isinstance(location,(str,Path)):
                path=Path(location)
                if path.is_file() and path.suffix=='.json':roots.add(path.resolve())
    for name in ('data/bestiary/bestiary-xmm.json','data/spells/spells-xphb.json','data/feats.json','data/items.json','data/items-base.json'):
        path=ROOT/'5etools-src'/name
        if path.is_file():roots.add(path)
    roots.add(HERE/'warlord-pack-assets.json')
    return {f.relative_to(ROOT).as_posix():sha(f) for f in sorted(roots) if f.is_relative_to(ROOT)}


@contextmanager
def writer(name,fields):
    with NamedTemporaryFile(dir=HERE,delete=False) as raw:
        temporary=Path(raw.name)
        with gzip.GzipFile(fileobj=raw,mode="wb",mtime=0,filename="",compresslevel=3) as gz:
            stream=io.TextIOWrapper(gz,encoding="utf-8-sig",newline="")
            w=csv.writer(stream,lineterminator="\n");w.writerow(fields)
            def record(row):w.writerow(row)
            record.compressed_bytes=raw.tell
            try:yield record
            finally:stream.flush();stream.detach()
    replace(temporary,HERE/name)


@contextmanager
def physical_writer(prefix,parts):
    part=None;write=None;size=0;name=""
    def close():
        nonlocal part
        if part:
            part.__exit__(None,None,None);parts.append((name,size,(HERE/name).stat().st_size));part=None
    def emit(row):
        nonlocal part,write,size,name
        if write is None or write.compressed_bytes()>=64*1024**2:
            close();n=len(parts)+1
            name=prefix+("opportunities.csv.gz" if n==1 else f"opportunities-{n:02d}.csv.gz")
            part=writer(name,DETAIL);write=part.__enter__();size=0
        write(row);size+=1
    try:yield emit
    finally:close()


def material():
    return sorted(p for p in HERE.glob("extension_damage*.py")
                  if not any(x in p.stem for x in ("publish","check","audit","bench","inventory","report")))


def accepted_folders(folder):
    # This first production revision differed only by the one failing save-only
    # Apothecary branch. An incompletely produced Apothecary row is never used.
    old="632f5c6fc9d5bb38724bbf2d3d2243ede7d95be6129a22d2811c3088fa2bf062"
    corrected="47ced44c58e91446a0a7dc53cf2ae3bc1274276910735bfab177b17ea6eb8f86"
    late="0dfe05b8b80e9cd5486d1099c16e78836ff5b17a4ab45ac9b9620bc178ba49e0"
    amb="5df7ead6835495c966c03bbe2b0a791acb9c3929b1d10a52c10d13be5c4db565"
    bodies="a2fd5c690767d8bcafed5937e2a4b8a4a82a24d8d4a077b5b7b24b11144e3b51"
    past="f7b4f62d5f97ae51b4e612f2bc59a95e3167bcccd2ca76532c8264357bef523a"
    pack="1fdcdbc24b5eb77e3c1ec6b8d62abc8e043ec43e5b3b9fc8d5586345efd25ed6"
    compatible="6f62aa0224ca5c75ff82139ff6d59fb9ab3427153e3d634ec60df5a0e0d8bf73"
    celerity="74fea0595001c02b8b101387153391d93fdb9a61f6a4681dcb201373c829bd2b"
    certificates=HERE/"extension-damage-input-revisions.json"
    if certificates.is_file():
        evidence=json.loads(certificates.read_text("utf8"))
        if code_stamp()==evidence["current"]:
            from extension_damage_late import affected
            from extension_damage_finish import affected as last
            from extension_damage_diseases import affected as diseases
            weapon_changes=evidence.get("warlordWeaponChanged",{})
            same_weapon=lambda cls,k,lv:lv not in weapon_changes.get(k,())
            def former(cls,k,lv):
                return cls!="Warlord" and not (cls=="Gunslinger" and lv>=2) and "Order of the Mutant" not in k
            def plain(cls,k,lv):
                return former(cls,k,lv) and cls!="Ranger (Ambuscade)" and not affected(k,lv) and not last(k,lv) and not diseases(k,lv) and not (cls=="Apothecary" and lv>=6)
            return [(folder,None,"当前版"),
                    (WORK/("rows-"+celerity[:16]),same_weapon,"同卡的受训武器核对结果与本次逐字段相同"),
                    (WORK/("rows-"+compatible[:16]),same_weapon,"Celerity显式条件、实际近远武器在这些卡逐项等价"),
                    (WORK/("rows-"+pack[:16]),lambda cls,k,lv:same_weapon(cls,k,lv) and not (cls=="Gunslinger" and lv>=2) and "Order of the Mutant" not in k,
                              "军阀装备已统一，枪手机动与变种教团配方均未触及此格"),
                    (WORK/("rows-"+past[:16]),former,"军阀、枪手与实际配制突变剂的机会未触及该格"),
                    (WORK/("rows-"+bodies[:16]),lambda cls,k,lv:former(cls,k,lv) and not diseases(k,lv),"具名疾病与两场高等配方增量未触及该角色等级"),
                    (WORK/("rows-"+amb[:16]),lambda cls,k,lv:former(cls,k,lv) and not last(k,lv) and not diseases(k,lv),"血族、病原与拼接同伴的具名伤害修订未触及该角色等级"),
                    (WORK/("rows-"+late[:16]),lambda cls,k,lv:former(cls,k,lv) and cls!="Ranger (Ambuscade)" and not last(k,lv) and not diseases(k,lv),"先发游侠与末次具名修订均未触及该角色等级"),
                    (WORK/("rows-"+corrected[:16]),plain,"具名附加动作未取得，其他输入与数值语义相同"),
                    (WORK/("rows-"+old[:16]),lambda cls,k,lv:cls!="Apothecary" and plain(cls,k,lv),
                              "药剂师专用语句及未取得的具名能力均不触及该格")]
    prior=WORK/("source-snap-"+old)
    choices=[(folder,None,"当版")]
    if not prior.is_dir() or folder.name=="rows-"+old[:16]:return choices
    changed=[]
    for f in material():
        a=prior/f.name
        if not a.is_file():return choices
        if f.read_bytes()!=a.read_bytes():changed.append(f.name)
    shared=("parity_profiles","characters","character_spells","physiology","casting_book","library","books","source_actions_chassis",
            "source_actions_first","source_actions_delta","source_actions_delta2","source_actions_delta3","body_pools","spell_growth","apothecary_formulas")
    if any(not (prior/(n+".py")).is_file() or (HERE/(n+".py")).read_bytes()!=(prior/(n+".py")).read_bytes() for n in shared):return choices
    if changed!=["extension_damage_conditions.py"]:return choices
    a=(prior/changed[0]).read_text("utf8")
    line='                        elif e["kind"]=="save" and not e.get("half"):e=dict(e,firstFailRider=bonus)\n'
    if a.count(line)==1 and a.replace(line,"")==(HERE/changed[0]).read_text("utf8"):
        choices.append((WORK/("rows-"+old[:16]),lambda cls,k,lv:cls!="Apothecary","旧版仅药剂师专用表达式变化；其余全源逐字相同"))
    return choices


def witness_index():
    path=HERE/"extension-damage-named-tests.csv"
    if not path.is_file():return {}
    with path.open(encoding="utf-8-sig",newline="") as f:
        return {(r["身份"],int(r["等级"]),r["lane"]):r["见证"] for r in csv.DictReader(f) if r["判定"]=="条件EX"}


def publish(partial=False,folder=None,pre_scc=False):
    if not partial and not pre_scc:
        from official_damage_barbs_extension_final import finalize
        return finalize()
    folder=folder or revision();stamp=code_stamp()
    if folder!=WORK/("rows-"+stamp[:16]):raise ValueError("当前发行签名不一致")
    ss=subjects();seen=set();phases=defaultdict(list);published=[];phys=set();used=set();covered=Counter()
    from official_apothecary_dpr import amend,edition as formula_edition
    proofs=witness_index()
    prefix="extension-damage-ready-" if partial or pre_scc else "extension-damage-"
    counts=Counter();parts_files=[]
    with ExitStack() as stack:
        fixed=stack.enter_context(writer(prefix+"profiles.csv.gz",(*FIX,*(n+f for n in VIEWS for _,f in FIELDS))))
        choice=stack.enter_context(writer(prefix+"fixed-cards.csv.gz",CHOICE))
        detail=stack.enter_context(physical_writer(prefix,parts_files))
        for directory,valid,provenance in accepted_folders(folder):
            for file in sorted(directory.glob("*-subject.json.gz")):
                with gzip.open(file,"rt",encoding="utf8") as fp:d=json.load(fp)
                key=d["identity"];s=ss[key];lv=d["level"]
                if valid and not valid(s.cls,key,lv):continue
                if d["revision"][:16]!=directory.name[5:] or not 1<=lv<=s.limit:raise ValueError((file,"版本、级别越界"))
                if (key,lv) in seen:continue
                if s.cls!=d["cls"]:raise ValueError((file,"底盘不符"))
                d=amend(d,'baseline',complete=not partial)
                if d is None:continue
                seen.add((key,lv));covered[provenance]+=1
                if directory==folder:phys.add(d["physics"])
                elif d["physics"] not in ("314a86d83627b80c4fd7e172ba1ad91793ae3bf56f35fb6be5fc9236c3c5927a",
                                          "a475107f1adb0dbd7f3208061772ee8158dbc26253d1883a46acccd08394c480",
                                          "bd75cc345e34a0112ca4768352e6176b2e19bf96404fcaae397f47cc3d43e609",
                                          "245d0e47714eb4b4cacc6b529936a0c7712e4d14f42c884de1b6311552d7e11c",
                                          "ecb219d58f68520508bdae3093f8a923a21868216aff762c88fe98c97b36a724",
                                          "320193163eb2c073e19664e4a245b1584704f92513c71785e5f826a229746159"):
                    raise ValueError(("历史数值核心未认证",directory,d["physics"]))
                by=defaultdict(list);wrote=set()
                for identity,rel,label,w,lane,h,source in d["records"]:
                    if identity!=key or w<=0:raise ValueError((file,identity,w))
                    part=d["values"][h];shelf=SHELF_NAMES[rel]
                    by[rel,lane].append((label,w,h,part))
                    if h not in used:
                        detail((h,dump(part)));used.add(h)
                    if (rel,label) not in wrote:
                        c=d["choices"][str(rel)+"|"+label]
                        choice((key,shelf,lv,label,w,source,c["career"],dump(c["prepared"]),dump(c["slots"]),dump(c["formulas"]),
                                dump(c.get("theories",[])),dump(c["weapons"]),c.get("packFeat",""),dump(c.get("scores",[]))))
                        wrote.add((rel,label));counts["fixed_cards"]+=1
                    fixed((key,shelf,lv,lane,label,w,h,source,part["N"]["attributed"],part["own"]["attributed"],part["base"],part["unit"],part["scarce"],part["rich"],
                           *(part[v][f] for v in VIEWS for f,_ in FIELDS)))
                    counts["fixed_lanes"]+=1
                want={(rel,lane) for rel in book_cases(s) for lane in LANES}
                if by.keys()!=want:raise ValueError((file,"书架或六栏不齐",want-by.keys()))
                stage=next(t for t,(a,b) in enumerate(TIER_LEVELS,1) if a<=lv<=b)
                for (rel,lane),parts in by.items():
                    parts.sort(key=lambda p:p[0])
                    if len({p[0] for p in parts})!=len(parts) or abs(math.fsum(p[1] for p in parts)-1)>1e-12:
                        raise ValueError((key,lv,lane,"配置重叠或份额不闭合"))
                    values=[]
                    for _,w,_,v in parts:
                        values.append((w,(v["N"]["attributed"],v["own"]["attributed"],v["base"],v["base"]-v["unit"],
                                           v["unit"],v["scarce"],v["rich"],v["N"]["pct"],v["own"]["pct"])))
                    cols=[math.fsum(w*nums[i] for w,nums in values) for i in range(9)]
                    if not all(math.isfinite(x) and x>=-1.e-8 for x in cols) or abs(cols[2]-cols[3]-cols[4])>1.e-9:
                        raise ValueError((key,lv,lane,"归属和总值不闭合",cols))
                    proof=hashlib.sha256(dump([(label,w,h) for label,w,h,_ in parts]).encode()).hexdigest()
                    uncertainty=math.fsum(w*d["se_bound"] for _,w,_,d in parts)
                    lower=grade(lane,max(0.,cols[2]-2*uncertainty),stage);upper=grade(lane,cols[2]+2*uncertainty,stage)
                    line=(key,SHELF_NAMES[rel],book_key(key,rel),s.cls,lv,stage,CN[lane],lane,*cols[:3],grade(lane,cols[2],stage),
                          *cols[3:],len(parts),proof,proofs.get((key,lv,lane),""),uncertainty,lower if lower==upper else lower+" ～ "+upper)
                    published.append(line);phases[key,rel,stage,lane].append(line);counts[SHELF_NAMES[rel]]+=1
    want={(k,lv) for k,s in ss.items() for lv in range(1,s.limit+1)}
    if not partial and seen!=want:raise ValueError(("尚未齐",len(seen),len(want),list(want-seen)[:5]))
    if len(phys)>1:raise ValueError("投骰内核混用")
    phase=[]
    for (key,rel,t,l),items in sorted(phases.items()):
        low,high=TIER_LEVELS[t-1];high=min(high,ss[key].limit)
        if len(items)!=high-low+1:continue
        items.sort(key=lambda x:x[4]);pivot=list(items[0]);pivot[4]=""
        for i in (8,9,10,12,13,14,15,16,17):pivot[i]=fmean(r[i] for r in items)
        pivot[11]=grade(l,pivot[10],t);pivot[18]=sum(r[18] for r in items)
        pivot[19]=hashlib.sha256("".join(r[19] for r in items).encode()).hexdigest()
        pivot[20]=" | ".join(dict.fromkeys(r[20] for r in items if r[20]))
        pivot[21]=fmean(r[21] for r in items)
        lower=grade(l,max(0.,pivot[10]-2*pivot[21]),t);upper=grade(l,pivot[10]+2*pivot[21],t)
        pivot[22]=lower if lower==upper else lower+" ～ "+upper;phase.append(pivot)
    published.sort(key=lambda r:(r[0],r[1],r[4],LANES.index(r[7])))
    save(prefix+"levels.csv.gz",LEVEL,published);save(prefix+"tiers.csv",LEVEL,phase)
    save(prefix+"opportunity-parts.csv",("物理文件","不同候选与机会任务数","压缩字节"),parts_files)
    counts.update(levels=len(published),tiers=len(phase),identity_levels=len(seen),distinct_physical_choices=len(used))
    metrics={"release":prefix.strip("-"),"bandVersion":DPR_SCALE_VERSION,"rules":stamp,"optionalFormulaRules":formula_edition(),"physics":sorted(phys),
             "officialDice":NUMERIC_VERSION,"samples":{"screen":256,"full":8192,"seed":7313621},
             "counts":dict(counts),"identityLevelProofs":dict(covered),"opportunityParts":[r[0] for r in parts_files],"numericCoverageComplete":seen==want,
             "complete":seen==want and not (partial or pre_scc),"status":"基础物理签出；正式总机会另合入银光队友与法杖"}
    if not (partial or pre_scc):
        from extension_damage_checks_publish import validate
        from extension_damage_checks_ceiling import audit
        validate(prefix)
        metrics["rawEXScreened"]=audit(prefix)
        files=[prefix+v for v in ("levels.csv.gz","tiers.csv","profiles.csv.gz","opportunity-parts.csv","fixed-cards.csv.gz",
                                 "kernel-controls.csv","named-tests.csv","rule-inventory.csv.gz","barbs-seats.csv","method.md",
                                 "input-revisions.json","ambuscade-opening.csv","warlord-help.csv","warlord-weapons.csv","validation.json",
                                 "raw-screen.csv.gz","ceilings.csv","official-scorer-controls.csv")]
        files.extend(r[0] for r in parts_files)
        metrics["sha256"]={name:sha(HERE/name) for name in files}
        metrics["sourceBooks"]=source_book_hashes(ss)
        metrics["officialParentManifestSHA256"]=sha(HERE/"dpr-run.json")
    path=HERE/(prefix+"run.json")
    with NamedTemporaryFile(dir=HERE,delete=False,mode="w",encoding="utf8") as fp:
        fp.write(json.dumps(metrics,ensure_ascii=False,indent=2));fp.write("\n");temp=Path(fp.name)
    replace(temp,path)
    print("扩展逐级／阶段／配置",counts,flush=True)
    return len(published),len(phase)
