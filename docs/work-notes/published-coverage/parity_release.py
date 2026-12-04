"""Reconcile every result before promoting a rerunnable public release and its predecessor receipts."""
import argparse
import hashlib
import json
import re
import shutil
from collections import Counter, defaultdict
from decimal import Decimal
from math import isfinite
from pathlib import Path

from library import HERE,ROOT,TMP,CORE,catalogue,read,write,write_bytes
from parity_inputs import WORK
from run_trial import digest


PREVIOUS = "2026-12-01"
CURRENT = "2026-12-02"
MAIN_ARTIFACTS = (
    "scores.csv","ranks.md","changes.md","components.csv.gz","career-environments.csv","related-book-careers.csv",
    "matched-book-tiers.csv","matched-book-levels.csv.gz","functional-levels.csv.gz","score-level-net.csv.gz",
    "gate-evidence.csv.gz","run-cells.csv","repeatability.csv","damage-levels.csv.gz","damage-tiers.csv.gz",
    "controlled-tiers.csv.gz","field-tiers.csv.gz","measured-files.csv","book-parent-measured-files.csv",
    "official-functional.csv","official-controlled-features.csv.gz","official-roles.csv.gz","official-totals.csv",
    "official-totals-qualification-inputs.csv.gz","official-totals-run.json","official-gates.csv.gz",
    "official-gate-inputs.csv.gz","setting-damage-raw.csv.gz","setting-damage-seat-bridge.csv.gz",
    "setting-damage-weighted-deltas.csv","setting-damage-grade-impact.csv","valda-selective-scores.csv",
    "parity-score-changes.csv","parity-impact.md","expansion-scope.csv","expansion-granted-features.csv.gz",
    "parity-character-inputs.csv","parity-equipment-replacements.csv","official-parity-probe-cells.csv.gz",
    "official-parity-control-deltas.csv","official-parity-fields.csv.gz","official-parity-days.csv.gz",
    "official-parity-gates.csv.gz","official-parity-cap-changes.csv","official-parity-functional-id.txt",
    "regional-inputs.csv","selective-parity-preparations.csv","selective-parity-components.csv",
    "parity-source-fixtures.zip","parity-source-fixtures.csv","warlord-pack-paid-cards.csv","parity-archive-provenance.json",
    "parity-regional-overlays.csv","parity-encounter-overlays.csv","official-parity-control-confirmations.csv",
    "parity-fixed-controlled-seats.csv.gz","parity-before-subclass.csv.gz","parity-branch-harm-eligibility.csv.gz",
    "parity-branch-harm-class-seats.csv.gz","parity-branch-harm-observations.csv.gz","official-parity-inherited-cells.csv",
    "dpr-run.json","dpr-levels.csv.gz","dpr-tiers.csv","official-totals-damage-inputs.csv.gz","parity-official-dpr-verification.json",
    "parity-joined-results.csv.gz","parity-observations-run.json")


def remember():
    target=WORK/"previous"
    target.mkdir(parents=True,exist_ok=True)
    existing=target/"release-files.csv"
    if not existing.is_file() and (HERE/"parity-run.json").is_file():
        release=json.loads((HERE/"parity-run.json").read_text("utf8"))
        from parity_predecessor import restore
        restore(release,target)
    manifest=existing if existing.is_file() else HERE/"release-files.csv"
    for row in read(manifest):
        name=row["产物"];local=target/name
        if not local.exists():
            source=HERE/name
            if digest(source)!=row["SHA256"]:raise ValueError(("previous snapshot has drifted",name))
            shutil.copyfile(source,local)
        if digest(local)!=row["SHA256"]:raise ValueError(("previous result copy",name))
    if not existing.exists():shutil.copyfile(manifest,existing)
    for name in ("identities.csv","source-effects.csv.gz","source-effects-audit.csv.gz","source-effects-counts.csv"):
        if not (target/name).exists() and (HERE/name).is_file():shutil.copyfile(HERE/name,target/name)
    return target


def validate_score_table(folder):
    from calibrate import project
    from dpr.resource_matrix.model import TIER_LEVELS
    ss=catalogue()[0]
    scales={int(r["Tier"]):tuple(float(r[c]) for c in ("净增中心pp","档序中心","每pp斜率"))
            for r in read(HERE.parent/"tier-adventure-days/field-trial/conversion.csv")}
    groups=defaultdict(list);components=defaultdict(lambda:[0.,0.])
    for r in read(folder/"components.csv.gz"):
        v=components[r["身份"],int(r["Tier"]),r["环境"]]
        for j,col in enumerate(("混合贡献pp","诗人贡献pp")):v[j]+=float(r[col])
    values={};canonical={}
    for r in read(folder/"scores.csv"):
        k=r["身份"];t=int(r["Tier"]);key=k,t
        if key in values:raise ValueError(("duplicate tier",key))
        values[key]=r;groups[k].append(r)
        if r["书目条件"]=="同书与必要依赖":canonical[key]=r
        seats=components[k,t,r["主版本"]]
        if max(abs(q-float(r[s+"队净增pp"])) for q,s in zip(seats,("混合","诗人")))>1e-7:raise ValueError(("team terms",key))
        for env,label,cap in (("标准","标准","标准资格上限"),("设定加权","设定加权","设定资格上限")):
            pair=components[k,t,env]
            if not all(map(isfinite,pair)):raise ValueError(("invalid seat",key,env))
            _,score,grade=project(sum(pair)/2,scales[t],r[cap])
            if (score,grade)!=(float(r[label+"分"]),r[label+"档"]):raise ValueError(("score projection",k,t,env))
    expected={(k,t) for k,s in ss.items() if s.group not in ("旧中文档案对照","同书本职配对对照")
              for t,(lo,_) in enumerate(TIER_LEVELS,1) if lo<=s.limit}
    if set(canonical)!=expected:raise ValueError(("source scope",set(canonical)^expected))
    for k,items in groups.items():
        count=sum(int(r["本阶出版等级数"]) for r in items)
        avg={s:sum(float(r[s+"分"])*int(r["本阶出版等级数"]) for r in items)/count for s in ("标准","设定加权")}
        selected="设定加权" if avg["设定加权"]>avg["标准"]+1e-10 else "标准"
        if any(r["主版本"]!=selected or (r["综合档"], Decimal(r["综合定档分"])) !=
               (r[selected+"档"], Decimal(r[selected+"分"])) for r in items):
            raise ValueError(("whole career environment",k))
    text=(folder/"ranks.md").read_text("utf8")
    def printed_name(s):
        name=s.cn if s.cn==s.name or s.mapped or s.branch else f"{s.cn} · {s.name}"
        return name.replace("|","／")
    for t in range(1,5):
        section=text.split(f"## T{t} 子职",1)[1].split("\n## ",1)[0]
        actual=[]; displayed=Counter()
        for line in section.splitlines():
            if not line.startswith("|"):continue
            fields=[c.strip() for c in line.strip("|").split("|")]
            if len(fields)==8 and (m:=re.fullmatch(r"([A-Z]+[+\-]*)（(\d+\.\d{3})）",fields[4])):
                score=Decimal(m[2]);actual.append(score)
                displayed[fields[0],fields[1],fields[3],m[1],score]+=1
        expected=Counter((printed_name(ss[k]),CORE.get(r["本职"],r["本职"]),r["范围"],r["综合档"],Decimal(r["综合定档分"]))
                         for (k,stage),r in canonical.items() if stage==t and not ss[k].base)
        if displayed!=expected or actual!=sorted(actual,reverse=True):
            raise ValueError(("subclass name, grade, score or sort order",t,list((expected-displayed).items())[:3]))
    base_table=text.split("## 十三个基础职业\n",1)[1].split('<a id=',1)[0]
    classes=[tuple(c.strip() for c in line.strip("|").split("|")) for line in base_table.splitlines() if " · " in line]
    def base_tiers(k):
        return tuple(f"{r['综合档']}（{Decimal(r['综合定档分']):.3f}）" if (r:=canonical.get((k,t))) else "—" for t in range(1,5))
    expected_classes=[(printed_name(ss[k]),*base_tiers(k)) for k in sorted(CORE)]
    if classes!=expected_classes:raise ValueError("a base-class row has the wrong order, grade or score")
    section=text.split("## UA、合作出版与协力者本职\n",1)[1].split("\n## ",1)[0]
    expansion_rows=[tuple(c.strip() for c in line.strip("|").split("|")) for line in section.splitlines() if line.startswith("|")][2:]
    expanded={k for k,t in canonical if ss[k].base and k not in CORE}
    expected_expanded=Counter((printed_name(ss[k]),ss[k].source,*base_tiers(k)) for k in expanded)
    if Counter((*row[:2],*row[3:]) for row in expansion_rows)!=expected_expanded:
        raise ValueError("an expansion or sidekick row has the wrong source, grade or published tier range")
    return values,canonical


def validate(folder,extension_levels,extension_tiers):
    from dpr.resource_matrix.model import CN,LANES
    ss=catalogue()[0]
    values,canonical=validate_score_table(folder)
    proof=json.loads((folder/"parity-official-dpr-verification.json").read_text("utf8"))
    if (proof["sourceManifest"]!=digest(folder/"dpr-run.json") or proof["checks"]["身份"]!=153 or
            proof["checks"]["与已冻结综合定档逐位相同的个人数值"]!=36240):
        raise ValueError("official physical evidence does not match this release")
    physical=json.loads((folder/"dpr-run.json").read_text("utf8"))
    for filename,checksum in physical["sha256"].items():
        if Path(filename).name!=filename:raise ValueError(("unexpected physical attachment path",filename))
        source_file=folder/filename if (folder/filename).is_file() else HERE/filename
        if digest(source_file)!=checksum:raise ValueError(("staged physical attachment has a different source",filename))
    source={(r["计算身份"],int(r["等级"]),r["分项"]):r for r in read(extension_levels)}
    phase={(r["计算身份"],int(r["Tier"]),r["分项"]):r for r in read(extension_tiers)}
    required={(k,lv,CN[l]) for k,s in ss.items() if s.cls not in CORE and s.group not in ("旧中文档案对照","同书本职配对对照")
              for lv in range(1,s.limit+1) for l in LANES}
    scopes={r["身份"]:int(r["有效等级"]) for r in read(folder/"expansion-scope.csv")}
    if len(required)!=len(LANES)*sum(scopes.values()) or not required<=source.keys():raise ValueError("missing native expansion damage measurement")
    from official_func_total_manifest import PERSONAL
    official_personal=folder/PERSONAL if (folder/PERSONAL).exists() else HERE/PERSONAL
    official_raw={(r["身份"],int(r["等级"]),r["分项"]):r for r in read(official_personal)}
    joined=set();signed_official=set();raw_keys=set()
    for r in read(folder/"damage-levels.csv.gz"):
        k=r["身份"],int(r["等级"]),r["分项"]
        if k in raw_keys:raise ValueError(("repeated source damage cell",k))
        raw_keys.add(k)
        if k in official_raw:
            if any(Decimal(r[f])!=Decimal(official_raw[k][f]) for f in ("N可归因%","own可归因%")):
                raise ValueError(("official personal measurement was not reproduced",k))
            signed_official.add(k)
        if k not in source:continue
        if k in joined or any(Decimal(r[f])!=Decimal(source[k][f]) for f in ("N可归因%","own可归因%")):
            raise ValueError(("unrounded native value was not reproduced",k))
        joined.add(k)
    if not required<=joined:raise ValueError("missing an official expansion raw damage join")
    if len(signed_official)!=18120 or signed_official!=set(official_raw):raise ValueError("missing a certified official personal damage cell")
    matched=set();aspects={}
    for name,col,n in (("damage-tiers.csv.gz","伤害分项",6),("controlled-tiers.csv.gz","分项",11),("field-tiers.csv.gz","岗位",34)):
        seen=defaultdict(set)
        for r in read(folder/name):
            k,t=r["身份"],int(r["Tier"]);v=(r.get("环境",""),r[col]);key=k,t
            if v in seen[key]:raise ValueError(("duplicate aspect",key,v))
            seen[key].add(v)
            if col=="伤害分项" and (k,t,v[1]) in phase:
                other=phase[k,t,v[1]]
                for a,b in (("日常N可归因%","N可归因%"),("自身追加own可归因%","own可归因%"),("正式全资源查档%","查档用未舍入%")):
                    if abs(float(r[a])-float(other[b]))>1e-7:raise ValueError(("expansion DPR mismatch",k,t,v,a))
                matched.add((k,t,v[1]))
        if seen.keys()!=values.keys() or any(len(x)!=n for x in seen.values()):raise ValueError(("incomplete aspect",name))
        aspects[name]=sum(map(len,seen.values()))
    if matched!={key for key in phase if key[:2] in values}:raise ValueError("unjoined expansion damage tier")
    official={(r["身份"],int(r["Tier"])):r for r in read(folder/"official-totals.csv")}
    if len(official)!=604 or any((r["档位"],float(r["综合定档分"]))!=(values[k]["标准档"],float(values[k]["标准分"])) for k,r in official.items()):
        raise ValueError("independent official totals disagree")
    return {"canonical_tiers":len(canonical),"all_book_tiers":len(values),"source_levels":len(required)//6,
            "official_tiers":len(official),"expansion_raw_lanes":len(source),"exact_expansion_personal_values":2*len(joined),
            "matched_expansion_tier_lanes":len(matched),"aspects":aspects}


def rules_digest(path):
    return hashlib.sha256(json.dumps(path,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def promote(folder,levels,tiers):
    folder=folder.resolve();old=remember()
    checked=validate(folder,levels,tiers)
    from parity_fixtures import verify as verify_inputs
    verified=verify_inputs(folder/"parity-measurement-fixtures.zip")
    from parity_source_fixtures import verify as verify_sources
    amended=verify_sources(folder/"parity-source-fixtures.zip")
    files=set(MAIN_ARTIFACTS)|{"parity-measurement-fixtures.zip","parity-sampling.csv.gz"}
    for source in ("measured-files.csv","book-parent-measured-files.csv"):
        for row in read(folder/source):
            n=row["文件"]
            if digest(folder/n)!=row["SHA256"]:raise ValueError(("raw receipt",n))
            files.add(n)
    # Include any new current receipts explicitly staged for this review.
    files.update(f.name for f in folder.iterdir() if f.is_file() and not f.name.endswith("-staging.json") and f.name not in ("release-files.csv","parity-run.json")
                 and not any(mark in f.name for mark in ("-ready-","-ready.","-partial-","-partial.")))
    physical=json.loads((folder/"dpr-run.json").read_text("utf8"))
    files.update(n for n in physical["sha256"] if (folder/n).is_file())
    # A producer can retain the familiar "ready" filename after the whole
    # personal grid is signed. Its completion manifest certifies those bytes.
    from parity_personal_scores import RUNS
    for name in RUNS:
        if not (folder/name).is_file():continue
        personal=json.loads((folder/name).read_text("utf8"))
        if personal.get("complete") is not True:
            files.discard(name);continue
        n=personal["file"]
        if Path(n).name!=n or digest(folder/n)!=personal["sha256"]:raise ValueError(("incomplete certified personal source",name,n))
        files.add(n)
    missing=[n for n in files if not (folder/n).is_file()]
    if missing:raise ValueError(("incomplete publication",sorted(missing)))
    old_entries={r["产物"]:r for r in read(old/"release-files.csv")}
    checks={n:digest(folder/n) for n in sorted(files)}
    for n in files:
        if Path(n).name!=n:raise ValueError(("unexpected publication path",n))
        if n in old_entries and digest(HERE/n) not in (old_entries[n]["SHA256"],checks[n]):
            raise ValueError(("concurrent change since predecessor snapshot",n))
    from parity_predecessor import finish as previous_files
    archive,supplements=previous_files(old,[folder/n for n in sorted(files)])
    # Attach independent physical and reaction studies without replacing their
    # authors' original measurements. The complete native ledger is validated above.
    inputs={}
    for pattern in ("extension-damage-*","barbs-*","official-barbs-*","parity-*","ambuscade-*","specialist-action-*","warlord-pack-*"):
        for f in HERE.glob(pattern):
            if (f.is_file() and f.suffix in (".csv",".gz",".json",".md",".zip") and f.name not in files
                    and f.name!="parity-run.json" and "-ready-" not in f.name):
                inputs[f.name]=digest(f)
    for f in (levels,tiers,archive,*supplements,HERE/"parity-previous-probes.zip"):
        inputs[f.name]=digest(f)
    if any(n not in inputs for n in (levels.name,tiers.name)):raise ValueError("missing physical release proof")
    tx={"version":CURRENT,"previous_manifest":digest(old/"release-files.csv"),"previous_archive":archive.name,
        "previous_supplements":[p.name for p in supplements],
        "validation":checked,"recoverable_participant_levels":verified,"recoverable_source_files":amended,"files":checks,"studies":inputs}
    tx["identity"]=rules_digest(tx)
    pending=WORK/"publish-in-progress.json";write_bytes(pending,json.dumps(tx,ensure_ascii=False,indent=2).encode("utf8"))
    ordered=sorted(files-{"scores.csv","ranks.md"})+["scores.csv","ranks.md"]
    backup=WORK/("rollback-"+tx["identity"])
    backup.mkdir(exist_ok=True)
    ledger=backup/"before.json"
    affected=[*ordered,"release-files.csv","parity-run.json"]
    if ledger.is_file():before=json.loads(ledger.read_text("utf8"))
    else:
        before={}
        for name in affected:
            source=HERE/name
            before[name]=digest(source) if source.is_file() else None
            if before[name] is not None:shutil.copyfile(source,backup/name)
        write_bytes(ledger,json.dumps(before,sort_keys=True).encode("utf8"))
    touched=[]
    try:
        for n in ordered:
            write_bytes(HERE/n,(folder/n).read_bytes());touched.append(n)
        all_names=set(old_entries)|files|set(inputs)
        write("release-files.csv",["产物","字节","SHA256"],((n,(HERE/n).stat().st_size,digest(HERE/n)) for n in sorted(all_names)))
        touched.append("release-files.csv");tx["release_files"]=digest(HERE/"release-files.csv")
        write_bytes(HERE/"parity-run.json",(json.dumps(tx,ensure_ascii=False,indent=2)+"\n").encode("utf8"))
        touched.append("parity-run.json");verify_current()
    except BaseException:
        for name in reversed(touched):
            if before[name] is None:
                (HERE/name).unlink(missing_ok=True)
            elif digest(backup/name)==before[name]:
                write_bytes(HERE/name,(backup/name).read_bytes())
            else:raise ValueError(("corrupted rollback copy",name))
        raise
    pending.unlink(missing_ok=True)
    return tx["identity"]


def verify_current():
    raw=json.loads((HERE/"parity-run.json").read_text("utf8"))
    identity=raw.pop("identity");signed=raw.pop("release_files")
    if rules_digest(raw)!=identity or digest(HERE/"release-files.csv")!=signed:
        raise ValueError("incomplete or mixed parity release")
    for r in read(HERE/"release-files.csv"):
        p=(HERE/r["产物"]).resolve()
        if p.parent!=HERE.resolve() or p.stat().st_size!=int(r["字节"]) or digest(p)!=r["SHA256"]:
            raise ValueError(("published artifact differs",r["产物"]))
    for n,v in {**raw["studies"],**raw["files"]}.items():
        if digest(HERE/n)!=v:raise ValueError(("current result checksum",n))
    from parity_predecessor import verify as verify_previous
    verify_previous(raw)
    from official_func_total_manifest import verify_final_dpr
    verify_final_dpr()
    return identity


def predecessor_rows(filename):
    manifest=json.loads((HERE/"parity-run.json").read_text("utf8"))
    from parity_predecessor import previous_rows
    return previous_rows(manifest,filename)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("step",choices=("remember","check","promote","verify"))
    p.add_argument("--folder",type=Path,default=WORK/"results")
    p.add_argument("--levels",type=Path,default=HERE/"extension-damage-levels.csv.gz")
    p.add_argument("--tiers",type=Path,default=HERE/"extension-damage-tiers.csv")
    a=p.parse_args()
    if a.step=="remember":print(remember())
    elif a.step=="check":print(validate(a.folder,a.levels,a.tiers))
    elif a.step=="promote":print(promote(a.folder,a.levels,a.tiers))
    else:print(verify_current())
