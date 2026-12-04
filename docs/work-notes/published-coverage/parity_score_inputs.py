"""Read the certified coordinates of the common DPR process before joining score modules."""
from functools import cache
from math import isfinite
from pathlib import Path
from library import CORE, HERE, catalogue, read
from dpr.resource_matrix.model import LANES,CN,TIER_LEVELS


@cache
def published_percentages(filename):
    rows={}
    for r in read(Path(filename)):
        key=r["计算身份"],int(r["等级"]),r["分项"]
        if key in rows or r["分项"]!=CN[r["lane"]]:
            raise ValueError(("ambiguous measured lane",key))
        rows[key]=(r["N可归因%"],r["own可归因%"],r["查档用未舍入%"])
    return rows


@cache
def expected_expansion_levels():
    required={(s.key,lv,CN[lane]) for s in catalogue()[0].values() if s.cls not in CORE
              and s.group not in ("旧中文档案对照","同书本职配对对照")
              for lv in range(1,s.limit+1) for lane in LANES}
    for r in read(HERE/"scores.csv"):
        if r["本职"] in CORE or r["书目条件"]!="关联书对照":continue
        first=TIER_LEVELS[int(r["Tier"])-1][0]
        required.update((r["身份"],lv,CN[lane]) for lv in range(first,first+int(r["本阶出版等级数"])) for lane in LANES)
    from valda_selective import SELECT
    required.update((SELECT,lv,CN[lane]) for lv in range(1,21) for lane in LANES)
    return required


@cache
def expansion_lanes(filename):
    records={}
    for key,percentages in published_percentages(filename).items():
        n,own,central=map(float,percentages)
        if not all(isfinite(x) and 0<=x<=100+1e-8 for x in (n,own,central)):
            raise ValueError(("invalid fraction of target HP",key,n,own,central))
        records[key]=(n/100,own/100)
    required=expected_expansion_levels()
    missing=required-records.keys()
    if missing:raise ValueError(("missing extension level and lane",len(missing),sorted(missing)[:3]))
    return records
