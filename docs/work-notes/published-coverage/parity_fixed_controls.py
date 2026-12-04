"""Compare the actual controlled reference characters across both public measurement pipelines."""
from collections import defaultdict
from library import HERE,read,write
from parity_inputs import GROUPS,WORK
from prepare import readzip
from legacy_checks import AXES


def check(root=WORK,folder=None):
    folder=folder or root/"results"
    expected=defaultdict(dict)
    for row in read(folder/"official-parity-probe-cells.csv.gz"):
        l=int(row["等级"]);axis=AXES.index(row["分项"]);case="ABCD".index(row["题目"])
        for key,role in (("Ref","替补"),("Bard","固定诗人")):
            k=key,"panel",axis,case;v=float(row["本次联合实测"+role])
            if k in expected[l] and abs(expected[l][k]-v)>1e-9:
                raise ValueError(("different independent references within official panel",l,k))
            expected[l][k]=v
    for row in read(HERE/"official-ward.csv.gz"):
        k=row["身份"]
        if k not in ("Ref","Bard"):continue
        lv=int(row["等级"]);locked=int(row["保留主动作和专注"])
        index=(("箭阵","光耀").index(row["危险"])*4+("集中","分散").index(row["站位"])*2+("齐射","集火").index(row["火力"]))*2+locked
        for i,n in enumerate(("综合任务达成","独立护持交付")):expected[lv][k,"ward",index,i]=float(row[n])
    for row in read(HERE/"official-alarms.csv.gz"):
        k=row["身份"]
        if k not in ("Ref","Bard"):continue
        lv=int(row["等级"])
        index=(("先攻","豁免","指定一人豁免").index(row["任务"])*8+
               ("集中","分散").index(row["站位"])*4+int(row["保留主动作和专注"]))
        expected[lv][k,"alarm",index,0]=float(row["指定目标全部达成"])
    from parity_peer_inputs import legacy as official_reference
    for lv in range(1,21):
        source=official_reference(lv)
        for k,alias in (("Ref","Ref"),("Bard","Bard@fixed")):
            for i,value in enumerate(source[alias]["civil"]):expected[lv][k,"civil",i,0]=value
            for i,row in enumerate(source[alias]["joint"]):
                for j,value in enumerate(row):expected[lv][k,"joint",i,j]=value
    ledger=[]
    for group in GROUPS:
        for lv in range(1,21):
            values=readzip(root/group/"legacy"/f"level-{lv}.json.gz")
            if len(expected[lv])!=2*(44+32+24+6+36):raise ValueError(("incomplete common independent seat reference",lv))
            for (k,name,i,j),answer in expected[lv].items():
                v=values[k][name][i];actual=v if name in ("alarm","civil") else v[j]
                if abs(actual-answer)>1e-8:raise ValueError(("different fixed controlled reference",group,lv,k,name,i,j,actual,answer))
                ledger.append((group,lv,k,name,i,j,actual,answer))
    write(folder/"parity-fixed-controlled-seats.csv.gz",
          ["人物组","等级","固定席","任务","场景或分项","题目或读数","扩展同场值","官方同场值"],ledger)
    return len(ledger)


if __name__=="__main__":print(check(),"matched controlled reference values")
