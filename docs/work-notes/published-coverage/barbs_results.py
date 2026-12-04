"""Read paired observations and expose complete, same-world day and field results."""
from functools import lru_cache
import gzip
import json
from library import TMP,HERE

WORK=TMP/"barbs"
PAID="@paid-drops"
FIXED="Bard@fixed"
AMB=("base:Ranger (Ambuscade)/UARanger","Ranger (Ambuscade)/Guardian/UARanger",
     "Ranger (Ambuscade)/Seeker/UARanger","Ranger (Ambuscade)/Stalker/UARanger")


def packed(p):
    return json.loads(gzip.decompress(p.read_bytes()))


def confirm_label(group):
    return {"official":"official-confirmation","purchases":"purchase-confirmation",
            "ambuscade":"ambuscade-confirmation","final-selective":"selective-confirmation"}.get(group,"published-confirmation")


@lru_cache(8)
def _archive(group,study=None):
    import hashlib
    tag="selective" if group=="final-selective" else group if group in ("official","purchases","ambuscade") else "published"
    if group=="purchases":
        tag={"purchase-refund":"purchases-refund","purchase-confirmation-strict":"purchases-strict",
             "purchase-refund-strict":"purchases-redeemed-strict"}.get(study,tag)
    meta=json.loads((HERE/f"barbs-{tag}-run.json").read_text("utf8"));path=HERE/meta["archive"]
    for name,digest in meta.get("overlays",{}).items():
        if hashlib.sha256((HERE/name).read_bytes()).hexdigest()!=digest:raise ValueError(("银光增量来源不符",name))
    with path.open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest()!=meta["sha256"]:raise ValueError(("银光公开核对包哈希不符",path))
    for name,expected in meta.get("overlays",{}).items():
        if hashlib.sha256((HERE/name).read_bytes()).hexdigest()!=expected:raise ValueError(("银光补片签名不符",name))
    return path,meta


def study_plan(study):
    local=WORK/(study+'-plan.json')
    if local.is_file():return json.loads(local.read_text('utf8'))
    from zipfile import ZipFile
    group={'official-confirmation':'official','published-confirmation':'final-production','selective-confirmation':'final-selective',
           'ambuscade-confirmation':'ambuscade'}.get(study,'purchases')
    archive,meta=_archive(group,study)
    if study!=meta['study']:raise ValueError(('无法从该公开包恢复所需研究',study,meta['study']))
    with ZipFile(archive) as z:out=json.loads(z.read('plan.json'))
    if out['revision']!=meta['engine'] or len(out['jobs'])!=meta['jobs']:raise ValueError(archive)
    return out

@lru_cache(5)
def _public(group,region,lv,archive_only,study=None):
    from zipfile import ZipFile
    import hashlib
    path,m=_archive(group,study);key=f"{group}/{region}/{lv}/"
    with ZipFile(path) as z:
        old=z.read(key+"archive.json.gz")
        if archive_only:return json.loads(gzip.decompress(old)),None
        anchor=z.read(key+"anchor.json.gz") if m["anchor"]=="on" else old
        data=z.read(key+"observed.json.gz");receipt=json.loads(z.read(key+"receipt.json"))
    assert receipt["inputs"]["engine"]==m["engine"] and receipt["inputs"]["policies"]==hashlib.sha256(anchor).hexdigest()
    assert receipt["output"]==hashlib.sha256(data).hexdigest()
    return json.loads(gzip.decompress(anchor)),json.loads(gzip.decompress(data))

@lru_cache(6)
def _load(group,region,lv,study):
    if study=="archive":return packed(WORK/"policies"/group/region/f"level-{lv}.json.gz"),None
    spec=json.loads((WORK/(study+"-plan.json")).read_text("utf8"))
    anchor=spec.get("anchor","legacy")
    plan_file=WORK/("policies-on" if anchor=="on" else "policies")/group/region/f"level-{lv}.json.gz"
    plans=packed(plan_file)
    n=next(q[3] for q in spec["jobs"] if q[:3]==[group,region,lv])
    file=WORK/"batches"/spec["revision"]/group/region/f"level-{lv}-0-{n}.json.gz"
    receipt=json.loads(file.with_suffix(".receipt.json").read_text("utf8"))
    if receipt["inputs"]["engine"]!=spec["revision"] or receipt["inputs"]["n"]!=n:
        raise ValueError(("配对来源发生变化",group,region,lv))
    import hashlib
    if hashlib.sha256(plan_file.read_bytes()).hexdigest()!=receipt["inputs"]["policies"]:raise ValueError("原组战术来源已经变动")
    blob=file.read_bytes()
    if hashlib.sha256(blob).hexdigest()!=receipt["output"]:raise ValueError(("配对输出校验失败",file))
    data=json.loads(gzip.decompress(blob))
    return plans,data


def absolute(group,region,lv,mode="on",study=None,*,public=False,resolved=True):
    """Return two day dictionaries and one two-seed field dictionary. Values are fractions.

    archive reads the unmodified published observations; legacy/on/off use the same
    frozen trial. A final official read requires absolute runs on every draw.
    """
    if mode not in ("archive","legacy","on","off"):raise ValueError(mode)
    study=study or confirm_label(group)
    local=WORK/"policies"/group/region/f"level-{lv}.json.gz" if mode=="archive" else WORK/(study+"-plan.json")
    archived=public or not local.is_file()
    plans,data=(_public(group,region,lv,mode=="archive",study) if archived else
                _load(group,region,lv,"archive" if mode=="archive" else study))
    if data and study==confirm_label(group) and not data["absolute"] and data.get("anchor")!="on":
        raise ValueError("正式接口需要绝对确认或相同种子下的完整on源")
    days=[{},{}];fields={}
    if mode=="archive":
        for j in range(2):
            for k,r in plans["days"][j].items():
                who,di,shell=k.rsplit("|",2)
                days[j][who,int(di),int(shell)]={"means":r[2],"policy":r[0],"spellPlan":r[1]}
        for k,r in plans["fields"].items():
            who,i,c,h=k.rsplit("|",3);fields[who,int(i),int(c),int(h)]=(r[1],r[2])
    else:
        n=data["n"];choice=("legacy","on","off").index(mode)
        for row in data["days"]:
            who,di,shell,rep,at,up,off=row[:7]
            old=plans["days"][rep][f"{who}|{di}|{shell}"]
            if len(row)>10 and row[10] is not None:basis=[x/n for x in row[10]]
            elif data.get("anchor")=="on":basis=[x-y/n for x,y in zip(old[2],up,strict=True)]
            else:basis=old[2]
            change=up if mode=="on" else off if mode=="off" else [0.]*6
            v=old[2] if mode=="on" and data.get("anchor")=="on" and not data.get("absolute") else [x+y/n for x,y in zip(basis,change,strict=True)]
            if data.get("absolute") and any(not -1e-11<=x<=1+1e-11 for x in v):raise ValueError((who,di,shell,rep,v))
            pol=row[11][choice] if len(row)>11 else old[0]
            days[rep][who,di,shell]={"means":v,"policy":pol,"spellPlan":old[1]}
        for row in data["fields"]:
            who,i,c,h,rep,at,up,off=row[:8]
            old=plans["fields"][f"{who}|{i}|{c}|{h}"]
            if len(row)>11 and row[11] is not None:basis=row[11]/n
            elif data.get("anchor")=="on":basis=old[1+rep]-up/n
            else:basis=old[1+rep]
            value=old[1+rep] if mode=="on" and data.get("anchor")=="on" and not data.get("absolute") else basis+(up if mode=="on" else off if mode=="off" else 0.)/n
            if data.get("absolute") and not -1e-11<=value<=1+1e-11:raise ValueError((who,i,c,h,rep,value))
            fields.setdefault((who,i,c,h),[None,None])[rep]=value
    if resolved and mode!="archive" and group in ("official","final-production","final-shelves","final-selective") and study==confirm_label(group):
        from barbs_named_results import apply as apply_joint
        apply_joint(group,region,lv,mode,days,fields,archived)
    weights=plans["weights"] if group=="official" else {}
    for period in days:
        for (k,d,s),row in list(period.items()):
            if k=="Bard":period.setdefault((FIXED,d,s),dict(row))
            if k in weights:
                alt=period[k+PAID,d,s];p=weights[k]
                period[k,d,s]={**row,"means":[(1-p)*a+p*b for a,b in zip(row["means"],alt["means"],strict=True)]}
        for (k,d,s),r in period.items():
            r["gain"]=r["means"][0]-period["Ref",d,s]["means"][0]
    for (k,i,c,h),v in list(fields.items()):
        if k=="Bard":fields.setdefault((FIXED,i,c,h),tuple(v))
        if k in weights:
            p=weights[k];fields[k,i,c,h]=tuple((1-p)*a+p*b for a,b in zip(v,fields[k+PAID,i,c,h],strict=True))
    fields={k:tuple(v) for k,v in fields.items()}
    return days,fields


def observations(group,region,lv,study,*,public=False):
    archived=public or not (WORK/(study+"-plan.json")).is_file()
    plans,base=_public(group,region,lv,False,study) if archived else _load(group,region,lv,study)
    if group in ("official","final-production","final-shelves","final-selective") and study==confirm_label(group):
        from barbs_named_results import add_observations
        base=add_observations(group,region,lv,base,public=archived)
    return plans,base
