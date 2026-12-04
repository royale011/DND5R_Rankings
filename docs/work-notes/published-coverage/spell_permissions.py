"""Keep cross-list copying, Divine Intervention and simulacrum grants inside the same table's publication permissions."""
from collections import defaultdict
from functools import cache
from library import catalogue,DATA,load,DROPS
from books import archive,optional_shelves,scope,spell_owner
from dpr.resource_matrix.model import spell_data
def shelves(s,related=False):
    b=optional_shelves(s,related)
    return [s.book,*sorted(b-{s.book})] if s.book in b else sorted(b)
def meta(r):
    return dict(level=r['level'],conc=any(x.get('concentration') for x in r['duration']),ritual=bool(r.get('meta',{}).get('ritual')),
                time=r['time'][0],source=r['source'],material=r.get('components',{}).get('m'))
def attach(w):
    records=archive()[0];official=spell_data()
    allowed={b for s in catalogue()[0].values() for b in scope(s)|optional_shelves(s,True)}
    native_sources=set(load(DATA/'spells/index.json'))|{DROPS}
    additions=defaultdict(dict)
    for b in sorted(allowed):
        if b in native_sources:continue
        for (kind,n,_,_),(r,_) in records.get(b,{}).items():
            if kind!='spell' or not all(k in r for k in ('level','time','range','duration')):continue
            if n in official:
                old=meta(official[n][0]);new=meta(r)
                if all(old[k]==new[k] for k in ('level','conc','ritual','time','material')):continue
            additions[n][b]={**meta(r),'cleric':spell_owner(r,'Cleric')}
    for n,books in additions.items():
        if n in w['spells']:w['spells'][n]={**w['spells'][n],'officialBase':n in official,'permissionBooks':books}
    from spell_actions import for_spell
    candidates={(r['source'],n) for n,(r,_) in official.items()}
    candidates.update((b,n) for n,books in additions.items() for b in books)
    w['printedRays']={b+'/'+n:v for b,n in sorted(candidates) if (v:=for_spell(n,b))}
    w['defaultRays']={n:ray for n,(r,_) in official.items() if (ray:=w['printedRays'].get(r['source']+'/'+n))}
    from book_parents import register
    from books import paired_shelves
    from casting_book import grant_rows
    register()
    tables={}
    for s in catalogue()[0].values():
        for linked in paired_shelves(s):
            key=s.key+(' [关联出版物]' if linked else '')
            domain=sorted({(gate,n) for gate,how,n in grant_rows(s.key) if how=='always'}) if s.cls=='Cleric' and not s.base else []
            named=sorted({n for _,how,n in grant_rows(s.key) if how in ('free','always','list')}) if not s.base else []
            tables[key]=dict(books=shelves(s,linked),clericDomain=domain,named=named)
    w['publishedTables']=tables
    return w
