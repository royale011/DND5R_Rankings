"""Verify the printed acquisition graph and the actual level scope for the extension parity run."""
import argparse
from collections import Counter
from pathlib import Path
from library import CORE, HERE, TMP, catalogue, read, write, walk, rel, sha


def coordinate(row,key,is_sub):
    ref=row.get(key) if isinstance(row,dict) else row
    if not isinstance(ref,str):return None
    parts=[s.strip() for s in ref.split("|")]
    pos=5 if is_sub else 3
    return (parts[0].casefold(),int(parts[pos])) if len(parts)>pos and parts[pos].isdigit() else None


def verify(output):
    roster=catalogue()[0]
    old=TMP/"parity/previous/identities.csv"
    baseline={r["身份"]:r for r in read(old if old.is_file() else HERE/"identities.csv")}
    catalog=[];reach=[];tiers=Counter()
    for k,s in roster.items():
        if s.cls in CORE or s.group in ("旧中文档案对照","同书本职配对对照"):continue
        key="classFeature" if s.base else "subclassFeature"
        indexed={(f["name"].strip().casefold(),lv):f for lv,f in s.features}
        direct={q for v in s.obj.get(key+"s",[]) if (q:=coordinate(v,key,not s.base))}
        reached=set(direct);stack=list(direct)
        while stack:
            q=stack.pop()
            for child in walk(indexed.get(q,{}).get("entries",[])):
                edge=coordinate(child,key,not s.base)
                if edge and edge not in reached:reached.add(edge);stack.append(edge)
        if not indexed.keys()<=reached:
            raise ValueError(("feature outside printed progression",k,indexed.keys()-reached))
        for q,raw in sorted(indexed.items(),key=lambda v:(v[0][1],v[0][0])):
            reach.append((k,s.source,q[1],raw["name"],"职业表" if q in direct else "从属引用",raw.get("page","")))
        catalog.append((k,s.cls,s.source,s.limit,"本职" if s.base else "子职或分支",len(direct),len(indexed),
                        int(baseline[k]["规则条数"]),len(indexed)-int(baseline[k]["规则条数"])))
        tiers[s.cls]+=s.limit
    expected={k for k,row in baseline.items() if row["本职"] not in CORE and row["范围"]!="旧中文档案对照"}
    if {r[0] for r in catalog}!=expected:
        raise ValueError(("predecessor and newly acquired identities need reconciliation",expected^{r[0] for r in catalog}))
    output=output.resolve();output.mkdir(parents=True,exist_ok=True)
    write(output/"expansion-scope.csv",["身份","本职","来源","有效等级","归属","职业表入口","具名取得特性","上轮目录数","取得数变化"],sorted(catalog))
    write(output/"expansion-granted-features.csv.gz",["身份","来源","原始等级","特性","取得路径","出版物页码"],reach)
    write(output/"identities.csv",list(next(iter(baseline.values()))),
          ((s.key,s.cls,s.name,s.cn,s.source,s.book,s.group,s.limit,s.branch,s.mapped,rel(s.path),len(s.features),sha([s.obj,s.features]))
           for s in roster.values() if s.group!="同书本职配对对照"))
    print(len(catalog),"base and subclass identities;",len(reach),"reachable individual feature rows;",sum(tiers.values()),"legal levels")


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--output",type=Path,default=TMP/"parity/results")
    verify(p.parse_args().output)
