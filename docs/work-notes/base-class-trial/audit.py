"""从输出文件独立重建 884 个主分与 104 个中心席位净增；核对容量、特殊规则和链接。"""
from collections import defaultdict
from functools import lru_cache
import gzip
from common import *
from gear import package,legal,attunement,native_items,START,PRIMARY,occupied
from corpus import variants
from days import SHELLS,Rear,alt_plans,morning,escort
from cards import Card
from panels import AXES
from report import display
from measure import BANDS
from seat_score import SCORE_COLUMN

num=lru_cache(maxsize=40000)(F)


def packed(name):
    with gzip.open(HERE/name,"rt",encoding="utf-8-sig",newline="") as f:yield from csv.DictReader(f)


def close(a,b):return abs(float(a)-float(b))<2e-9


def run():
    classes=set(CLASSES.values())
    r=read(HERE/"base-scores.csv")
    scores={(x["职业"],int(x["Tier"]),x["分项"]):x for x in r}
    assert len(scores)==len(r)==884 and set(x["职业"] for x in r)==classes
    expected={}
    for x in read(DPR/"tiers.csv"):
        if x["范围"]=="底盘":
            k=(x["职业"],int(x["Tier"]),x["分项"]);expected[k]=x
            assert (scores[k]["实值"],scores[k]["试读档"],scores[k]["证据"])==(x["查档用未舍入%"],x["DPR评级"],x["条件EX见证"])
    assert len(expected)==312
    dpr={(x["职业"],x["等级"],x["分项"]):(x["查档用未舍入%"],x["DPR评级"],x["条件EX见证"]) for x in read(DPR/"levels.csv") if x["范围"]=="底盘"}
    assert len(dpr)==1560 and dpr=={(x["职业"],x["等级"],x["分项"]):(x["既有有效削血%"],x["DPR档"],x["条件EX"]) for x in read(HERE/"dpr-levels.csv")}
    probe=defaultdict(lambda:[F(0),F(0),F(0)]);n=0
    for x in packed("probes.csv.gz"):
        k=x["职业"],int(x["Tier"]),x["分项"];a=probe[k];w=num(x["条件权重"])
        for j,prefix in enumerate("bu"):
            ps=tuple(num(x[prefix+i]) for i in "ABCD")
            assert all(0<=p<=1 for p in ps)
            a[j]+=w*sum(w0*p for w0,p in zip((40,25,20,15),ps))
        a[2]+=w;n+=1
    assert len(probe)==572
    for key,(sb,su,nlevels) in probe.items():
        a,b=TIER_LEVELS[key[1]-1];assert nlevels==b-a+1
        b,u=sb/nlevels,su/nlevels;row=scores[key]
        assert (b,u,u-b,100*(u-b)/(100-b))==tuple(num(row[field]) for field in ("替补达成%","整卡达成%","绝对增益pp","实值"))
    grouped=defaultdict(lambda:[0.0,0.0,0.0]);count=0
    for x in packed("day-decisions.csv.gz"):
        v,c,f,base=map(float,(x["整日达成"],x["晨间达成"],x["战斗达成"],x["同队替补"]))
        cw=int(x["战斗权重%"]);assert close(v,((100-cw)*c+cw*f)/100)
        if cw==60 and x["起始剩余槽方案"]=="1":
            a=grouped[x["职业"],x["Tier"],x["队伍"]];w=float(x["条件权重"])
            a[0]+=v*w;a[1]+=base*w;a[2]+=w
        count+=1
    assert len(grouped)==104
    for x in read(HERE/"overall-candidates.csv"):
        shell_gains=[]
        for j,k in enumerate(("混合净增pp","诗人队净增pp")):
            v,b,norm=grouped[x["职业"],x["Tier"],SHELLS[j]]
            gain=100*(v-b)/norm
            assert close(float(x[k]),gain)
            shell_gains.append(gain)
        assert close(float(x[SCORE_COLUMN]),sum(shell_gains)/2)
    assert len(read(HERE/"official-distribution.csv"))==68
    priest=Card("Cleric",3,WINDOWS[3],PRIMARY[0],plan=())
    bard=Rear("Bard",3,WINDOWS[3],PRIMARY[0],plan=())
    def two_preparations(k,rich):
        options=[]
        for candidate in alt_plans(priest,1):
            if len(candidate.plan or ())>k:continue
            for civil,slot,helper,intervention,_ in morning(candidate,bard,1,rich):
                options.append(.4*civil+.6*escort(candidate,bard,slot,helper,intervention)[0])
        return max(options)
    assert close(two_preparations(1,True),.95875) and close(two_preparations(2,True),1)
    assert close(two_preparations(2,False),.95875)
    for cls in ("Ranger","Paladin"):
        assert all(len(v.plan or ())<=1 for v in alt_plans(Card(cls,17,WINDOWS[3],plan=()),2))
    for cls in CLASSES:
        assert (ROOT/cnpage(cls)).is_file()
        for lv in LEVELS:
            assert sum(p for variant,p in variants(cls,lv))==1
            for variant,p in variants(cls,lv):
                for kit in PRIMARY:
                    held=package(cls,lv,kit,variant)
                    assert legal(cls,lv,held) and occupied(held)<=attunement(cls,lv)
    assert legal("Wizard",17,("staff","ring","cloak","hearth")) and not legal("Wizard",17,("staff","ring","cloak","helm"))
    assert legal("Artificer",18,("cube","ring","helm","bangle","cloak","wings")) and not legal("Artificer",20,("staff",))
    assert check(10,9)==1 and check(25,0)==0 and attack_chance(10,99)==F(19,20) and attack_chance(99,0)==F(1,20)
    historical={(x["职业"],x["分项"]):x for x in read(HERE/"t2-bridge.csv")};assert len(historical)==68
    assert all(float(x["差值"])==0 for x in historical.values() if x["原因"]=="相同正式DPR行")
    old_hash=hashlib.sha256((HERE/"base-scores.csv").read_bytes()).hexdigest()
    assert list(display(r,[(k,F(v)) for k,v in BANDS]))==list(display(r,None))
    alternate=list(display(r,[("S+",F(17))]));assert len(alternate)==len(r)
    assert any(a[6]!=b[6] for a,b in zip(alternate,display(r,None))) and old_hash==hashlib.sha256((HERE/"base-scores.csv").read_bytes()).hexdigest()
    for file in (*HERE.rglob("*.md"),HERE.parent/"2026-11-30-base-class-four-tiers.md"):
        for dest in re.findall(r"\]\(([^)\n]+)\)",file.read_text("utf-8")):
            if dest.startswith(("https:", "http:", "#")):continue
            assert (file.parent/dest.split("#")[0]).resolve().exists(),(file,dest)
    print(f"{n:,} 条逐级分项、{count:,} 条同日决策。884 个主分、104 个中心净增、13 页和 52 个综合候选通过。")


if __name__=="__main__":run()
