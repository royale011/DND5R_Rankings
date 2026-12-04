"""Join signed damage lanes at the official functional-score boundary."""
import csv,gzip,hashlib,io,json,math
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from official_func_controls import HERE,ROOT
from dpr.resource_matrix.model import CN

READY=("dpr-ready-levels.csv.gz","dpr-certified-lanes.csv.gz")
ACTIVE=ROOT/"tmp/published-coverage/dpr-jobs/active-run.json"
class PendingSignatures(Exception):pass


def staged(folder,*,raw_percentages=False):
    """Read a complete forthcoming physical release while its predecessor is still public."""
    folder=Path(folder).resolve()
    manifest=folder/"dpr-run.json"
    if not manifest.is_file():
        if (folder/"dpr-levels.csv.gz").is_file():raise PendingSignatures("暂存的 DPR 逐级表尚无同版本签名")
        return None
    data=json.loads(manifest.read_text("utf8"))
    tags=(data["rules"],data["dice"])
    for name in ("dpr-levels.csv.gz","dpr-tiers.csv"):
        path=folder/name
        if sha_file(path)!=data["sha256"][name]:raise ValueError(("staged DPR source hash",name))
    values,decimals=read_staged(folder/"dpr-levels.csv.gz",data["sha256"]["dpr-levels.csv.gz"],tags,data["levels"])
    return (decimals if raw_percentages else values),data


def sha_file(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()


@lru_cache(maxsize=2)
def read_staged(path,signature,tags,count):
    pool={};parents={}
    with gzip.open(path,"rt",encoding="utf-8-sig",newline="") as f:
        def records():
            for r in csv.DictReader(f):
                if (r["规则指纹"],r["投骰指纹"])!=tags:raise ValueError(("different rule or sampling source",r["身份"]))
                yield r
        n,overlap=merge(records(),path.name,pool,parents)
    if n!=count or overlap or len({k[0] for k in pool})*20*6!=n:
        raise ValueError(("staged official damage is incomplete",n,count))
    return pool,{k:v[1] for k,v in parents.items()}

def public_manifest():
    path=HERE/"dpr-run.json";final=HERE/"dpr-levels.csv.gz"
    if not path.is_file() or not final.is_file():raise PendingSignatures("没有本机任务，且公共DPR终表与签名清单尚未成套")
    manifest=json.loads(path.read_text("utf8"));expected=manifest["sha256"]["dpr-levels.csv.gz"]
    with final.open("rb") as f:actual=hashlib.file_digest(f,"sha256").hexdigest()
    if actual!=expected:raise ValueError(("公共DPR终表SHA256不符",expected,actual))
    return manifest

def revision():
    if ACTIVE.is_file():
        r=json.loads(ACTIVE.read_text("utf8"))
        signed=HERE/"dpr-run.json"
        if signed.is_file():
            released=json.loads(signed.read_text("utf8"))
            previous=released.get("previous_physical",{})
            if (previous.get("rules"),previous.get("dice"))==(r.get("rules"),r.get("dice")):
                r=released
    else:r=public_manifest()
    if not r.get("rules") or not r.get("dice"):raise PendingSignatures("DPR来源缺少规则或投骰指纹")
    return r["rules"],r["dice"]
def merge(records,origin,pool,parents):
    seen=set();overlap=0
    for row in records:
        key=row["身份"],int(row["等级"]),row["分项"]
        lv=key[1]
        if lv not in range(1,21) or key[2] not in CN.values():raise ValueError(("未知实际等级或伤害分项",origin,key))
        if row.get("lane") and CN.get(row["lane"])!=key[2]:raise ValueError(("中英文伤害分项不一致",origin,key,row["lane"]))
        if row.get("Tier") and int(row["Tier"])!=1+(lv>=5)+(lv>=11)+(lv>=17):raise ValueError(("Tier与实际等级不符",origin,key))
        if key in seen:raise ValueError(("同一签出文件重复身份等级分项",origin,key))
        seen.add(key)
        recorded=tuple(Decimal(row[n]) for n in ("N可归因%","own可归因%"))
        value=tuple(float(v)/100 for v in recorded)
        if any(not math.isfinite(v) or v<-1e-12 for v in value):raise ValueError((origin,key,value))
        if key in pool:
            if recorded!=parents[key][1]:
                raise ValueError(("已签N/own同键冲突",key,parents[key],origin,recorded))
            overlap+=1
        else:pool[key]=value;parents[key]=(origin,recorded)
    return len(seen),overlap

def load(*,with_partial=True,raw_percentages=False):
    names=([*READY] if with_partial else [])+["dpr-levels.csv.gz"]
    pool={};parents={};files=[];pending=[];expected=revision()
    for name in names:
        path=HERE/name
        if not path.is_file():continue
        raw=path.read_bytes()
        if name=="dpr-levels.csv.gz" and (HERE/"dpr-run.json").is_file():
            manifest=public_manifest()
            if (manifest["rules"],manifest["dice"])!=expected:
                pending.append((name,"其他指纹的完整发布"));continue
        rows=csv.DictReader(io.StringIO(gzip.decompress(raw).decode("utf-8-sig"),newline=""))
        embedded={"规则指纹","投骰指纹"}<=set(rows.fieldnames or ())
        if not embedded:
            if name!="dpr-levels.csv.gz":
                pending.append((name,"未标双指纹"));continue
            try:manifest=public_manifest()
            except PendingSignatures:pending.append((name,"待完整SHA清单"));continue
            if (manifest["rules"],manifest["dice"])!=expected:
                pending.append((name,"公共终表为其他规则版本"));continue
        stored=list(rows)
        tags={(r["规则指纹"],r["投骰指纹"]) for r in stored} if embedded else {expected}
        if len(tags)>1:raise ValueError(("单一DPR文件混入不同版本",name,sorted(tags)))
        if tags!={expected}:
            pending.append((name,"空签出或不同运行",sorted(tags)));continue
        display_counter=[0,0]
        def observed():
            for row in stored:
                display_counter[bool(str(row.get("查档用未舍入%","")).strip())]+=1
                yield row
        n,x=merge(observed(),name,pool,parents)
        files.append(dict(name=name,sha256=hashlib.sha256(raw).hexdigest(),rows=n,prior_equal=x,
                          version_binding="逐行双指纹" if embedded else "正式清单与SHA256",
                          signed_N_own_only=display_counter[0],also_has_display_percentage=display_counter[1]))
    if expected!=revision():raise PendingSignatures("读取期间 DPR 队列换版，等待新签出")
    if pending and not files:raise PendingSignatures(str(pending))
    values={k:v[1] for k,v in parents.items()} if raw_percentages else pool
    return values,dict(files=files,unique=len(pool),rules=expected[0],dice=expected[1],
                     excluded_other_or_unmarked_revision=pending)

def gradeable(who,t,base,levels,lanes,data):
    return all((k,l,n) in data for k in {*base,who} for l in levels(t) for n in lanes)

def all_component_cells(roster,lanes,data):
    return all((k,l,n) in data for k in roster for l in range(1,21) for n in lanes)

def check_join():
    row={"身份":"甲","等级":"1","分项":"近距持续","N可归因%":"1.0","own可归因%":"2"}
    pool={};provenance={}
    assert merge([row],"整级",pool,provenance)==(1,0)
    assert merge([{**row,"N可归因%":"1.0000"}],"逐栏",pool,provenance)==(1,1)
    try:merge([{**row,"N可归因%":"1.00000000000000000000001"}],"不同值",pool,provenance)
    except ValueError:pass
    else:raise AssertionError("不同的原始十进制值被合并")
    levels=lambda t:range(1,3)
    complete={(k,l,n):0 for k in ("候选","底盘甲","底盘乙") for l in levels(1) for n in ("近","远")}
    assert gradeable("候选",1,("底盘甲","底盘乙"),levels,("近","远"),complete)
    del complete["底盘乙",2,"远"]
    assert not gradeable("候选",1,("底盘甲","底盘乙"),levels,("近","远"),complete)
    from tempfile import TemporaryDirectory
    from unittest.mock import patch
    import sys
    with TemporaryDirectory() as tmp:
        directory=Path(tmp);final=directory/"dpr-levels.csv.gz"
        final.write_bytes(gzip.compress("身份,等级,分项,N可归因%,own可归因%\n甲,1,近距持续,1,2\n".encode("utf-8-sig"),mtime=0))
        (directory/"dpr-run.json").write_text(json.dumps({"rules":"test-rule","dice":"test-dice","sha256":{
            final.name:hashlib.sha256(final.read_bytes()).hexdigest()}}),"utf8")
        with patch.object(sys.modules[__name__],"HERE",directory),patch.object(sys.modules[__name__],"ACTIVE",directory/"absent.json"):
            assert revision()==("test-rule","test-dice")
            assert load(with_partial=False)[0]["甲",1,"近距持续"]==(.01,.02)
            old={"rules":"previous-rule","dice":"previous-dice"}
            publication=directory/"dpr-run.json"
            record=json.loads(publication.read_text("utf8"));record["previous_physical"]=old
            publication.write_text(json.dumps(record),"utf8")
            queue=directory/"queue.json"
            with patch.object(sys.modules[__name__],"ACTIVE",queue):
                queue.write_text(json.dumps(old),"utf8")
                assert revision()==("test-rule","test-dice")
                assert load(with_partial=False)[0]["甲",1,"近距持续"]==(.01,.02)
                queue.write_text(json.dumps({"rules":"future-rule","dice":"future-dice"}),"utf8")
                assert revision()==("future-rule","future-dice")
            final.write_bytes(final.read_bytes()+b"x")
            try:revision()
            except ValueError:pass
            else:raise AssertionError("公共文件SHA改变后仍被信任")
if __name__=="__main__":check_join();print("签出并集、原始十进制分歧与缺一栏停止定档均已核对。")
