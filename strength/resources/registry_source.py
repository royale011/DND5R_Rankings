"""Derive roster and shelf CSV views directly from named licensed source editions and reviewed labels."""
from pathlib import Path
import csv
from . import sources
def _write(p,headers,rows):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('w',encoding='utf-8-sig',newline='')as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(headers);w.writerows(rows)
def generate(folder):
    from .cold_cards import modules
    ss,*_=modules()
    from books import scope,optional_shelves
    from library import rel,sha
    folder=Path(folder)
    a=folder/'derived-published-identities.csv';b=folder/'derived-book-pairs.csv'
    _write(a,['身份','本职','名称','中文','来源','许可册','范围','截止级','分支','领域来源','源文','规则条数','原文指纹'],
           ((s.key,s.cls,s.name,s.cn,s.source,s.book,s.group,s.limit,s.branch,s.mapped,rel(s.path),len(s.features),sha([s.obj,s.features])) for s in ss.values()))
    _write(b,['身份','同书与具名依赖','默认整册选项','另开关联时增加的整册选项'],
           ((s.key,' / '.join(sorted(scope(s))),' / '.join(sorted(optional_shelves(s))),' / '.join(sorted(optional_shelves(s,True)-optional_shelves(s)))) for s in ss.values()))
    return a,b
