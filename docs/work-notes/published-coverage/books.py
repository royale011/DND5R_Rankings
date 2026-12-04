"""Source-qualified assets. A character never acquires a partner spell solely by sharing its name."""
from collections import Counter,defaultdict
from functools import cache
from library import ROOT,DATA,PARTNER,UA,TMP,HERE,ALIAS,CORE,DROPS,load,read,write,walk,plain,rel,sha,catalogue,registry
from dpr.resource_matrix.model import spell_data

# Split digital volumes of the same physical source have one source identifier.
# A printed cross-pack chassis is required. Optional siblings use a separate
# profile and cannot donate generic slots/equipment to the official character pool.
VALDA=frozenset(("ValdaPlayerPack","ValdaPlayerPack2","ValdaGunslinger"))
VALDA_UPDATE="ValdaSpire24"
PREREQ={"ktwe":("KT-CLL",),"KibblesWarlordPlayerPack":("KT-CLL",)}
TYPES=("class","subclass","spell","feat","optionalfeature","background","race","reward","item","baseitem","magicvariant","psionic","vehicle","monster")
def scope(s,related=False):
    own=s.book
    result={own,*PREREQ.get(own,())}
    if s.cls=='Gunslinger':result.add('ValdaGunslinger')
    if s.cls=='Warlord':result.add('KT-CLL')
    if s.mapped:result.add(s.source)
    if related and not s.mapped and own in VALDA:
        result.update(VALDA)
        if s.cls=='Gunslinger':result.add(VALDA_UPDATE)
    if related and own=='ObojimaOathOfDelivery':result.update(('ObojimaTallGrass','ObojimaTalesYatamon'))
    return frozenset(result)

def optional_shelves(s,related=False):
    """A printed reference is permission for that feature, not the rest of its source."""
    if s.mapped:return frozenset((s.source,))
    if related and s.book in VALDA:
        return VALDA|{VALDA_UPDATE} if s.cls=='Gunslinger' else VALDA
    if related and s.book=='ObojimaOathOfDelivery':return frozenset((s.book,'ObojimaTallGrass','ObojimaTalesYatamon'))
    if related and s.book=='KibblesWarlordPlayerPack':return frozenset((s.book,'KT-CLL'))
    return frozenset((s.book,))

def paired_shelves(s):
    return (False,True) if not s.mapped and (s.book in VALDA or s.book in ('ObojimaOathOfDelivery','KibblesWarlordPlayerPack')) else (False,)

@cache
def archive():
    _,_,bookfiles,meta,_=registry()
    files={p for ps in bookfiles.values() for p in ps}
    update=PARTNER/"collection/Mage Hand Press; Valda's Spire of Secrets - 2024.json"
    files.add(update)
    files.update((DATA/'spells').glob('spells-*.json'))
    files.update((DATA/'bestiary').glob('bestiary-*.json'))
    files.update(DATA/name for name in ('feats.json','items.json','items-base.json','magicvariants.json','optionalfeatures.json','races.json','backgrounds.json','rewards.json','psionics.json','vehicles.json') if (DATA/name).exists())
    files.update((DATA/'class').glob('class-*.json'))
    out=defaultdict(dict);aliases=[]
    for p in sorted(files):
        doc=load(p)
        for kind in TYPES:
            for r in doc.get(kind,()):
                if not isinstance(r,dict) or not r.get('name') or not r.get('source',r.get('inherits',{}).get('source')):continue
                src=r.get('source',r.get('inherits',{}).get('source'));name=r['name']
                if p==update:
                    if src!=VALDA_UPDATE or kind not in ('spell','item','baseitem','magicvariant','optionalfeature'):continue
                elif p.is_relative_to(PARTNER) and p not in bookfiles.get(src,[]):continue
                key=(kind,name,r.get('className',''),r.get('classSource',''))
                before=out[src].get(key)
                if before and len(str(before[0].get('entries','')))>len(str(r.get('entries',''))):continue
                out[src][key]=(r,p)
                if r.get('reprintedAs'):aliases.append((kind,name,src,r['reprintedAs']))
    return out,aliases

def spell_owner(r,cls):
    if r['name'] in spell_data() and spell_data()[r['name']][0]['source']==r['source']:
        return cls in spell_data()[r['name']][1]
    lists=r.get('classes',{})
    return any(x.get('name')==cls for k in ('fromClassList','fromClassListVariant') for x in lists.get(k,[]))
@cache
def book_spells(src,cls):
    if src=="KibblesWarlordPlayerPack":
        from warlord_pack import assets as pack_assets
        return {n:r for n,r in pack_assets("spell").items() if spell_owner(r,cls)}
    rows=archive()[0].get(src,{})
    return {name:r for (typ,name,_,_),(r,p) in rows.items() if typ=='spell' and spell_owner(r,cls)}
@cache
def assets(src,typ):
    if src=="KibblesWarlordPlayerPack":
        from warlord_pack import assets as pack_assets
        return pack_assets(typ)
    return {n:r for (k,n,_,_),(r,p) in archive()[0].get(src,{}).items() if k==typ}
def effective_spells(s,related=False):
    out={n:r for n,(r,owners) in spell_data().items() if s.cls in owners}
    for book in [*sorted(optional_shelves(s,related)-{s.book}),s.book]:out.update(book_spells(book,s.cls))
    return out
def price(r):
    cost=r.get('components',{}).get('m')
    return dict(cost=cost.get('cost',0) if isinstance(cost,dict) else 0,consume=bool(isinstance(cost,dict) and cost.get('consume')),
                attuned=bool(r.get('reqAttune') or r.get('inherits',{}).get('reqAttune')),rarity=r.get('rarity',r.get('inherits',{}).get('rarity','')))
def export():
    source,aliases=archive();subjects,_,_=catalogue();sc=Counter(s.source for s in subjects.values())
    stats=[];items=[];books=registry()[2]
    for src,rs in sorted(source.items()):
        c=Counter(x[0] for x in rs)
        if not rs:continue
        fps=sorted({rel(p) for r,p in rs.values()})
        stats.append((src,sc[src],*map(lambda k:c[k],TYPES),len(fps),' / '.join(fps[:2])))
        for (k,n,owner,_),(r,p) in rs.items():
            if k in ('class','subclass'):continue
            if k=='monster' and src!=DROPS:continue
            q=price(r)
            items.append((src,k,n,owner,r.get('level',''),r.get('school',''),q['rarity'],q['attuned'],q['cost'],q['consume'],rel(p),sha(r)))
    write('book-coverage.csv',['来源','评分身份数',*TYPES,'来源文件数','定位'],stats)
    write('asset-index.csv.gz',['来源','类别','名称','表主','环级','学派','稀有度','同调','材料cp','消耗材料','来源文件','对象指纹'],items)
    write('book-pairs.csv',['身份','同书与具名依赖','默认整册选项','另开关联时增加的整册选项'],((s.key,' / '.join(sorted(scope(s))),' / '.join(sorted(optional_shelves(s))),' / '.join(sorted(optional_shelves(s,True)-optional_shelves(s)))) for s in subjects.values()))
    print('来源',len(stats),'物件',len(items),'重印引用',len(aliases))
if __name__=='__main__':export()
