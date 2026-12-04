"""Compare concrete shared objects and the publisher's purchased-book roster, independently of the trial."""
from collections import Counter,defaultdict
from itertools import combinations
from pathlib import Path
import csv,hashlib,io,json,re,unicodedata

HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2]
COLL=ROOT/"5etools-homebrew/collection"
SRC="ValdaSpire24";EXTRA="ValdaSpire24Extras";PP="ValdaPlayerPack";PP2="ValdaPlayerPack2";GUN="ValdaGunslinger"
TEN=('Alchemist','Captain','Craftsman','Gunslinger','Investigator','Martyr','Necromancer','Warden','Warmage','Witch')
SKU={SRC:'出版商十职更新',EXTRA:'另册 Extras 待逐版取证',PP:'合作发行包一',PP2:'合作发行包二',GUN:'合作发行枪手包'}
KINDS=('class','subclass','subclassFeature','classFeature','feat','spell','monster','item','baseitem','race','optionalfeature')
SKIP={'source','page','otherSources','reprintedAs','classSource','subclassSource','hasFluff','hasFluffImages','fluff','classes','tokenHref','hasToken','foundryTokenScale','foundryImg','foundryData','foundryFlags','foundrySystem','hasVersions','soundClip','srd','basicRules','additionalSources','_versions','referenceSources','uniqueId','edition','miscTags','hasToken','legendaryGroup','style','colStyles','isClassic','entriesRendered','traitTags','senseTags','damageTagsSpell','savingThrowForcedSpell','languageTags','savingThrowForcedLegendary','connectedArea','alias','displayAs'}
BOOKS={SRC,EXTRA,PP,PP2,GUN}
CROSS="https://magehandpress.com/2025/10/cross-compatible-subclasses/"
ORIGIN={}
for cls,names in {
    'Captain':'Daggermark|Demon Brand|Dragon Banner|Eagle Banner|Holy Icon|Jolly Roger|Lion Banner|Siegeball Jersey|Skull Banner|Star-Spangled Banner|Star Wolf|Tower Banner|Yellow Sign',
    'Gunslinger':'Big Game Hunter|Deadeye|Grenadier|Gun Tank|Gun-Ko Master|High Roller|Laserist|Musketeer|Pistolero|Secret Agent|Space Cowboy|Spellslinger|Trick Shot|White Hat',
    'Vagabond':'Adrenaline Junkie|Brigand|Experiment X|Feylost|Gourmand|Houndmaster|Knight Errant|Mage Brand|Plague Doctor|Pugilist|Rōnin|Ronin|Troubadour',
}.items():
    ORIGIN.update({n:cls for n in names.split('|')})
TAG=re.compile(r'\{@([a-z0-9]+)\s?([^}]*)}',re.I)
PRODUCT="https://magehandpress.com/2026/01/free-2024-valdas-class-update/"
PACKLINK="https://magehandpress.com/2025/04/dnd-beyond-launch/"

def csvout(name,cols,rows):
    f=io.StringIO(newline='');w=csv.writer(f,lineterminator='\n');w.writerow(cols);w.writerows(rows)
    data=f.getvalue().encode('utf-8-sig');p=HERE/name
    if not p.exists() or p.read_bytes()!=data:p.write_bytes(data)

def normalized(s):
    s=unicodedata.normalize('NFKC',s).replace('’',"'").replace('‘',"'").replace('–','-').replace('—','-').casefold()
    def tag(m):
        tail=m[2].split('|');return tail[0] or m[1]
    old=None
    while s!=old:old=s;s=TAG.sub(tag,s)
    s=re.sub(r'\|(?:valda(?:spire24(?:extras)?|gunslinger|playerpack2?))(?=\||#|$)','|book',s,flags=re.I)
    return re.sub(r'\s+',' ',s).strip()

def content(v,which):
    if isinstance(v,str):
        x=normalized(v)
        if x in ('you gain the following benefits.','you gain the following benefits:','the following benefits are yours.'):return None
        return x
    if isinstance(v,list):
        seq=[content(x,which) for x in v];return [x for x in seq if x is not None]
    if isinstance(v,dict):
        out={}
        for k,x in v.items():
            if k=='tokenCustom' or k in SKIP or k.endswith('Tags') or k.startswith(('foundry','damageInflict','conditionInflict','savingThrow','spellAttack','abilityCheck','areaTags','variant','scalingLevelDice')):
                continue
            if k in ('classFeatures','subclassFeatures'):
                continue
            q=content(x,which)
            if q is not None:out[k]=q
        return out
    return v

def info(r,typ):
    if typ in ('class','subclass'):
        return {k:content(v,typ) for k,v in r.items() if k in ('hd','proficiency','startingProficiencies','classTableGroups','subclassTableGroups','additionalSpells','spellcastingAbility','casterProgression','optionalfeatureProgression','primaryAbility','multiclassing')}
    if typ in ('classFeature','subclassFeature','optionalfeature','feat'):
        return {k:content(r[k],typ) for k in ('entries','prerequisite','featureType','category','ability','additionalSpells','skillProficiencies','resist','expertise') if k in r}
    if typ=='spell':
        return {k:content(r[k],typ) for k in ('level','school','time','range','components','duration','meta','entries','entriesHigherLevel') if k in r}
    return content(r,typ)

def sources():
    paths=list(COLL.glob('*Valda*'))+list(COLL.glob('*Gunslinger*'))
    docs={}
    for p in sorted(set(paths)):
        j=json.loads(p.read_text('utf-8-sig'))
        owners={s['json'] for s in j.get('_meta',{}).get('sources',[])}
        for s in owners&BOOKS:docs[s]=j,p
    if BOOKS-set(docs):
        for sub in ('class','compendium','subclass'):
            for p in (COLL.parent/sub).glob('*Gunslinger*.json'):
                j=json.loads(p.read_text('utf-8-sig'));owners={s['json'] for s in j.get('_meta',{}).get('sources',[])}
                for s in owners&BOOKS:docs[s]=j,p
    if BOOKS-set(docs):raise ValueError(BOOKS-set(docs))
    return docs

def key(typ,r):
    return (typ,r['name'],r.get('className',''),r.get('subclassShortName',''),r.get('level','') if typ in ('classFeature','subclassFeature') else '')

def fingerprint(obj):return hashlib.sha256(json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()[:16]

def pairs():
    docs=sources()
    objs={s:{key(k,r):r for k in KINDS for r in j.get(k,[]) if r.get('source')==s} for s,(j,p) in docs.items()}
    comparisons=[];details=[]
    for book in (GUN,PP,PP2):
        for identity,right in sorted(objs[book].items(),key=lambda e:str(e[0])):
            typ,n,owner,which,lv=identity
            left=objs[SRC].get(identity)
            cross=any(x.get('source')==SRC for x in right.get('otherSources',[]))
            reverse=left is not None and any(x.get('source')==book for x in left.get('otherSources',[]))
            if left is None:
                status='引用该书但该处无第二份正文' if cross else '仅见数字条目';diff='';lh='';rh=''
            else:
                a,b=info(left,typ),info(right,typ);lh=fingerprint(a);rh=fingerprint(b)
                changed=[k for k in set(a)|set(b) if a.get(k)!=b.get(k)]
                status='机械字段同文' if not changed else '字段有异，见差异类别'
                diff='/'.join(sorted(changed))
                for field in sorted(changed):details.append((n,owner,typ,lv,book,field,fingerprint(a.get(field)),fingerprint(b.get(field))))
            comparisons.append((book,typ,owner,n,which,lv,'是' if cross else '否','是' if reverse else '否',status,diff,lh,rh))
    csvout('source-effects-valda-shared.csv',['数字版本','对象类型','本职','对象','子职简称','取得级','数字端明列实体书','实体端明列数字包','逐字段比较','差异字段','实体规则指纹','数字规则指纹'],comparisons)
    csvout('source-effects-valda-differences.csv',['名称','本职','类型','级','数字版本','差异字段','实体字段指纹','数字字段指纹'],details)
    roster=[]
    current={(k[0],k[1],k[2]):src for src in (PP,PP2,GUN) for k in objs[src] if k[0] in ('class','subclass')}
    for n in TEN:
        if n=='Gunslinger':roster.append((SRC,'class',n,n,'作者十职','铳士数字表','使用合作方底盘，实体版本逐特性另验',PRODUCT))
    for src in (SRC,EXTRA):
        for (typ,n,owner,_,_),r in objs[src].items():
            if typ not in ('class','subclass'):continue
            clan=owner if typ=='subclass' else n
            entitlement='作者十职' if clan in TEN and src==SRC else '数字归档，需独立出版身份'
            digital=current.get((typ,n,owner),'')
            note='数字入口重合，逐特性核文' if digital else '作者实体关联附表' if entitlement=='作者十职' else '另册或数字独占的身份待证'
            proof=PRODUCT if entitlement=='作者十职' else ''
            if typ=='subclass' and clan in ('Captain','Gunslinger','Vagabond') and n in ORIGIN and ORIGIN[n]!=clan:
                entitlement='出版社授权可选的跨本职适配'
                note='原本职 '+ORIGIN[n]+'，需 DM 启用适配规则后重算特定本职'
                proof=CROSS
            roster.append((src,typ,clan,n,entitlement,digital,note,proof))
    for src in (GUN,PP,PP2):
        for (k,n,owner,_,_),r in objs[src].items():
            if k in ('class','subclass'):roster.append((src,k,owner or n,n,'合作数字出版',src,'进入该数字产品的活动清单',PACKLINK))
    csvout('source-effects-valda-editions.csv',['数据来源','对象类型','本职','名称','出处层级','对应数字本','归档','出版依据'],sorted(roster,key=lambda v:(v[0],v[2],v[1],v[3])))
    print('digital subjects & physical routes',len(roster),'mechanical diffs',len(details))
    for book in (PP,PP2,GUN):
        picked=[x for x in comparisons if x[0]==book and x[8]!='仅见数字条目']
        print(book,Counter((r[1],r[8]) for r in picked))
        print([(r[1],r[3],r[9]) for r in picked if r[8].startswith('字段') and r[1] in ('spell','feat','subclassFeature','monster')])
    return docs,objs,comparisons
if __name__=='__main__':pairs()

