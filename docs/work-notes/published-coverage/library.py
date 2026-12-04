"""Resolve publication identities independently of a mirror's folder or a legacy rank."""
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path
import csv, gzip, hashlib, html, io, json, os, re, sys, tempfile, time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
from tools.rebuild_official_review_checklist import parse_rows,normalize_name,canonical_name,Row,SOURCE_CATEGORY_OVERRIDES
from dpr.published_sources import DROPS,DROPS_PATH
from dpr.resource_matrix.subclasses.catalog import SUPERSEDED
DATA=ROOT/'5etools-src/data';UA=ROOT/'5etools-unearthed-arcana';PARTNER=ROOT/'5etools-homebrew'
TMP=ROOT/'tmp/published-coverage'
ALIAS={"魔战士2024":"Magus2024","DrDhrolins24":"PartneredDDDoD","ObojimaOathOfDelivery":"ObojimaTalesYatamon"}
DISPLAY={'Magus2024':'魔战士2024','DnDBeyondDrops':'空际远坠'}
CORE={**dict(zip('Artificer Barbarian Bard Cleric Druid Fighter Monk Paladin Ranger Rogue Sorcerer Warlock Wizard'.split(),
                    '奇械师 野蛮人 吟游诗人 牧师 德鲁伊 战士 武僧 圣武士 游侠 游荡者 术士 魔契师 法师'.split()))}
NAMES={**CORE,'Blood Hunter':'血猎手','Pugilist':'拳斗士','Illrigger':'邪狱使','Gunslinger':'铳士','Magus':'魔战士','Mystic':'秘术师','Psion':'灵能使','Kindred':'血族',
       'Expert Sidekick':'专家协力者','Spellcaster Sidekick':'施法者协力者','Warrior Sidekick':'武者协力者'}
HERO={'Death Knight':'Paladin','Demon Hunter':'Ranger','Evoker':'Sorcerer','Hunter':'Ranger','Priest':'Cleric','Mage':'Wizard','Warrior':'Fighter','Shaman':'Barbarian'}
MORE={'BH2022','ktw','ktwe','KT-CLL','GuideDrakkenheim','ChroniclesOfEberron','ObojimaTalesYatamon','MercerMaestro','MercerGunslinger','MercerFundamentalChaos','PartneredDDDoD','Magus2024','LoRDToB'}
EXCLUDED={"CrookedMoon14":"CrookedMoon24","BH2020":"BH2022","BloodHunter":"BH2022","BHMagus":"Magus2024",
          "SterlingVermin":"Pugilist2024","GrimHollowPG14":"GrimHollowPG24","EldritchDrakkenheim24":"作者测试稿，另记版本状态"}
SUCCESSORS={**SUPERSEDED,
            "Warlock/The Celestial/XGE":"Warlock/Celestial Patron/XPHB",
            "Warlock/The Lurker in the Deep (UA)/UASorcererAndWarlock":"Warlock/The Fathomless/TCE",
            "Fighter/Purple Dragon Knight/XUA2025ForgottenRealmsSubclasses":"Fighter/Banneret/FRHoF",
            "Cleric/Knowledge Domain (PSA)/PSA":"Cleric/Knowledge Domain/FRHoF"}
SUCCESSORS["base:Warlord/ktw"]="base:Warlord/KT-CLL"
for _path in ("Chieftain","Commander","Noble","Packleader","Paragon","Tactician"):
    SUCCESSORS[f"Warlord/{_path}'s Presence/ktw"]=f"Warlord/{_path}'s Presence/KT-CLL"
def load(p):return json.loads(Path(p).read_text('utf-8-sig'))
def stable(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':'))
def sha(x):return hashlib.sha256(stable(x).encode('utf8')).hexdigest()
def rel(p):return Path(p).relative_to(ROOT).as_posix()
def write_bytes(p,b):
    if p.exists() and p.read_bytes()==b:return
    with tempfile.NamedTemporaryFile(dir=p.parent,mode='wb',delete=False) as temp:
        temp.write(b);pending=Path(temp.name)
    try:
        for attempt in range(7):
            try:os.replace(pending,p);break
            except PermissionError:
                if attempt==6:raise
                time.sleep(.03*2**attempt)
    finally:pending.unlink(missing_ok=True)
def write(name,header,rows):
    p=HERE/name;f=io.StringIO(newline='');w=csv.writer(f,lineterminator='\n');w.writerow(header);w.writerows(rows)
    b=f.getvalue().encode('utf-8-sig');b=gzip.compress(b,mtime=0,compresslevel=5) if p.suffix=='.gz' else b
    write_bytes(p,b)
def read(p):
    with (gzip.open if p.suffix=='.gz' else open)(p,'rt',encoding='utf-8-sig',newline='') as f:yield from csv.DictReader(f)
def walk(x):
    if isinstance(x,dict):
        yield x
        for v in x.values():yield from walk(v)
    elif isinstance(x,list):
        for v in x:yield from walk(v)
def paragraphs(x):
    if isinstance(x,str):yield x
    elif isinstance(x,list):
        for v in x:yield from paragraphs(v)
    elif isinstance(x,dict):
        for k in ('name','entries','entry','items','rows'):
            if k in x:yield from paragraphs(x[k])
def plain(x):
    s=' '.join(paragraphs(x))
    s=re.sub(r"\{@variantrule Advantage and Disadvantage\|[^|}]*\|(Advantage|Disadvantage)\}",r"\1",s,flags=re.I)
    return re.sub(r"\{@[a-zA-Z0-9]+ ([^}|]+)(?:\|[^}]*)?\}",r"\1",s)
def norm(x):return normalize_name(x).replace("’","'").casefold()
def actualcls(n):
    v=re.sub(r' \(UA\)$','',n)
    return HERO.get(v,v)
def compiled_record(row,records):
    if '_copy' not in row:return row
    ref=row['_copy'];fields=('name','source','className','classSource','subclassSource','subclassShortName','level')
    candidates=[v for v in records if v is not row and all(v.get(k)==ref[k] for k in fields if k in ref)]
    if not candidates:return row
    source=dict(compiled_record(candidates[0],records))
    # Structural copies ordinarily change the owner or the display name. Apply
    # feature-entry edits before evaluating their content.
    for key,mods in ref.get('_mod',{}).items():
        for mod in (mods if isinstance(mods,list) else [mods]):
            if not isinstance(mod,dict):continue
            op=mod.get('mode');items=mod.get('items',[]);items=items if isinstance(items,list) else [items]
            if op=='appendArr':source[key]=[*source.get(key,[]),*items]
            elif op=='prependArr':source[key]=[*items,*source.get(key,[])]
            elif op=='replaceTxt' and key in ('entries','*'):
                source['entries']=json.loads(re.sub(mod.get('replace',''),lambda m:mod.get('with',''),json.dumps(source.get('entries',[]),ensure_ascii=False),flags=re.I if 'i' in mod.get('flags','') else 0))
    source.update({k:v for k,v in row.items() if k!='_copy'})
    return source
@dataclass
class Subject:
    key:str
    cls:str
    name:str
    source:str
    cn:str
    group:str
    path:Path
    obj:dict
    features:list
    limit:int=20
    branch:str=''
    mapped:str=''
    book:str=''
    def __post_init__(self):
        if not self.book:self.book=self.source
    @property
    def base(self):return self.key==self.cls or self.key.startswith("base:")
@cache
def registry():
    from strength.damage.rebuild_inputs import seed as approved_source_rows
    seed=approved_source_rows()
    if os.environ.get('DND5R_RESOURCE_ARCHIVES')=='1':
        # Three translated records are searchable as unverified history.
        # Their local text cannot create a public scoring or DPR participant.
        manifest=load(ROOT/'strength/resources/archival-labels.json')
        seen={(r.name_en,r.source) for r in seed}
        seed=list(seed)
        for obj in manifest['records']:
            en=obj['class']+' - '+obj['name']
            if (en,obj['source']) not in seen:seed.append(Row('[ ]',en,obj['alias'],obj['source']))
        supplied=os.environ.get('DND5R_RESOURCE_IDENTITY_FILE')
        if supplied:
            # Extra locator seeds do not admit a participant. Publication decisions,
            # source hashes, shelf ownership and the level cap are checked separately.
            seen={(r.name_en,r.source) for r in seed}
            with Path(supplied).open(encoding='utf-8-sig',newline='') as stream:
                for r in csv.DictReader(stream):
                    if r['领域来源']:continue
                    en=r['名称'] if (r['身份']==r['本职'] or r['身份'].startswith('base:')) else r['本职']+' - '+r['名称']
                    if (en,r['来源']) not in seen:
                        seen.add((en,r['来源']));seed.append(Row('[ ]',en,r['中文'],r['来源']))
    books={ALIAS.get(s.strip(),s.strip()) for r in seed for s in r.source.split('+')}
    paths=sorted((DATA/'class').glob('class-*.json'))
    paths+=sorted({UA/p for p in load(UA/'_generated/index-sources.json').values() if (UA/p).is_file() and p.split('/')[0] in ('class','subclass','collection')})
    external=[]
    from strength.resources.upstream import committed as in_publication_tree
    for folder in ('collection','class','subclass','adventure','book'):
        for p in sorted((PARTNER/folder).glob('*.json')):
            if not in_publication_tree(PARTNER,p):continue
            # Read the first publisher block even when the generated index
            # only associates a source with a different JSON file.
            with p.open(encoding='utf-8-sig') as f:head=f.read(6000)
            if not any(t in head for t in ('"partnered"',*(f'"{b}"' for b in books|MORE))):continue
            d=load(p);sources=d.get('_meta',{}).get('sources',[])
            if any(s.get('partnered') or s.get('json') in books|MORE for s in sources):
                external.append(p)
    paths+=external
    objects=defaultdict(list);bookfiles=defaultdict(list);metadata={};assets=Counter()
    for p in paths:
        d=load(p)
        for s in d.get('_meta',{}).get('sources',[]):
            metadata[s['json']]=s
            bookfiles[s['json']].append(p)
        for typ in ('class','subclass','classFeature','subclassFeature','optionalfeature','psionic','spell','feat','race','item','magicvariant','baseitem','background','reward'):
            for o in d.get(typ,[]):
                if not isinstance(o,dict) or not o.get('source'):continue
                src=o['source'];allowed=p.is_relative_to(DATA) or p.is_relative_to(UA) or src not in EXCLUDED and (metadata.get(src,{}).get('partnered') or src in books|MORE)
                if not allowed:continue
                assets[src,typ]+=1
                if typ in ('class','subclass','classFeature','subclassFeature','optionalfeature','psionic'):
                    objects[typ].append((p,o))
    return seed,objects,bookfiles,metadata,assets
def cn_text(p):
    b=p.read_bytes()
    for enc in ('utf-8-sig','gb18030','utf-16'):
        try:s=b.decode(enc);break
        except UnicodeError:continue
    else:s=b.decode('gb18030','replace')
    s=re.sub(r'(?is)<(style|script)[^>]*>.*?</\1>',' ',s)
    s=re.sub(r'(?i)<(?:br|/p|/div|/h[1-6]|/tr)[^>]*>','\n',s)
    return html.unescape(re.sub(r'<[^>]*>',' ',s))
@cache
def catalogue():
    seed,objects,bookfiles,meta,assets=registry()
    by=defaultdict(list);allfeat={}
    for typ in ('class','subclass'):
        for p,r in objects[typ]:
            source=r['source'];owner=r.get('className','')
            by[typ,source,norm(owner),norm(r['name'])].append((p,r))
    for typ in ('classFeature','subclassFeature'):allfeat[typ]=[v for p,v in objects[typ]]
    uids=defaultdict(list)
    for typ in allfeat:
        for row in allfeat[typ]:
            tags=[row['name'],row['className'],row.get('classSource','PHB')]
            if typ=='subclassFeature':tags.extend([row['subclassShortName'],row.get('subclassSource',row.get('classSource','PHB'))])
            tags.extend([str(row['level']),row['source']])
            uids[typ,tuple(s.strip().casefold() for s in tags)].append(row)
    result={};missing=[];removed=[];checks=set();source_rows={}
    def select(name,src,cn,category=None):
        src=ALIAS.get(src,src)
        parts=name.split(' - ',1);bas=len(parts)==1
        owner='' if bas else parts[0];opt=parts[-1]
        typ='class' if bas else 'subclass'
        keys=[(typ,src,norm(owner),norm(opt))]
        if owner in ('Paladin','Ranger'):
            keys.extend((typ,src,norm(hero),norm(opt)) for hero,v in HERO.items() if v==owner)
        if ' (PS' in opt:keys.append((typ,src,norm(owner),norm(opt.rsplit(' (PS',1)[0])))
        matches=next((by[k] for k in keys if by[k]),[])
        if not matches:return None
        choose=lambda pair:(pair[1].get('classSource') in ('XPHB','EFA'),pair[1].get('edition')=='one',not bool(pair[1].get('_copy')))
        path,r=max(matches,key=choose)
        rec=compiled_record(r,[v for p,v in objects[typ]])
        cl=actualcls(rec.get('className',rec['name']))
        if owner.startswith('Ranger ('):cl=owner
        key=(cl if cl in CORE else 'base:'+cl+'/'+src) if bas else f"{cl}/{rec['name']}/{src}"
        if key in SUCCESSORS:
            reasons={"Cleric/Knowledge Domain (PSA)/PSA":"PSA 指向原 PHB 知识领域，现行 FRHoF 重印",
                     "Warlock/The Celestial/XGE":"XGE 的 reprintedAs 明列 XPHB 天界宗主",
                     "Warlock/The Lurker in the Deep (UA)/UASorcererAndWarlock":"深海意志原型，TCE 已出版"}
            reason="由作者 KT-CLL 印本的同谱系军阀取代" if src=='ktw' else reasons.get(key,"同谱系已有 FRHoF 的 5.5e 出版版")
            removed.append((key,SUCCESSORS[key],reason));return True
        who=r.get('className',r['name']);short=rec.get('shortName','')
        ft='classFeature' if bas else 'subclassFeature'
        assoc=[]
        for fp,fr in objects[ft]:
            if (fr.get('subclassSource') if not bas else fr['source'])!=src:continue
            if not bas and fr.get('subclassShortName')!=short:continue
            if fr.get('className') not in (who,'Generic') and not (bas and norm(fr.get('className',''))==norm(who)):continue
            assoc.append((fp,fr))
        # UA Strixhaven variant records point to Generic features by UID instead of duplicating their text.
        features={}
        for _,f in sorted(assoc,key=lambda pair:pair[1].get('classSource')==r.get('classSource')):
            obj=compiled_record(f,allfeat[ft]);lv=int(obj.get('level',1));features[lv,obj['name']]=obj
        refs=list(rec.get('classFeatures' if bas else 'subclassFeatures',[])); visited=set(); granted=set()
        while refs:
            ref=refs.pop()
            if isinstance(ref,dict):ref=ref.get(ft)
            if not isinstance(ref,str) or ref in visited:continue
            visited.add(ref);bits=[bit.strip() for bit in ref.split('|')]
            if len(bits)<(4 if bas else 6):continue
            bits[2]=bits[2] or 'PHB'
            if not bas:bits[4]=bits[4] or bits[2]
            if len(bits)==(4 if bas else 6):bits.append(bits[2] if bas else bits[4])
            bits[-1]=bits[-1] or (bits[2] if bas else bits[4])
            for feature in uids[ft,tuple(t.casefold() for t in bits)]:
                obj=compiled_record(feature,allfeat[ft])
                coord=(int(obj['level']),obj['name'])
                granted.add(coord)
                features.setdefault(coord,obj)
                refs.extend(x[ft] for x in walk(obj.get('entries',[])) if ft in x)
        if cl not in CORE and rec.get('classFeatures' if bas else 'subclassFeatures'):
            # Source JSONs can retain withdrawn sibling objects. Only a root
            # from this progression or a nested grant can put one on this card.
            features={k:v for k,v in features.items() if k in granted}
        group=category or ('TCE 协力者' if 'Sidekick' in cl else 'UA' if src.startswith(('UA','XUA')) else 'EGW对照' if src=='EGW' else '官方' if path.is_relative_to(DATA) or src==DROPS else '合作方／出版第三方')
        if src in ('PSA','PSK'):group='Plane Shift 出版对照'
        limit=10 if src=='TLotRR' else 20
        if bas and src in ('UARanger',):
            all_lv=[lv for lv,n in features];limit=max(all_lv,default=1)
        if src=='UARanger':limit=5
        obj=Subject(key,cl,rec['name'],src,cn,group,path,rec,[(lv,v) for (lv,n),v in sorted(features.items())],limit)
        if src=='ObojimaTalesYatamon' and rec['name']=='Oath of Delivery':
            obj.book='ObojimaOathOfDelivery'
            obj.source=obj.book
            obj.group='合作方独立发行／征集选作'
        if src=='KT-CLL' and cl=='Warlord':
            obj.book='KibblesWarlordPlayerPack';obj.group='合作公布／作者印本核算'
        if src=='ktwe' and cl=='Warlord':obj.group='合作方作者扩展附册'
        result[key]=obj;checks.add((src,norm(owner),norm(opt)));return obj
    for r in seed:
        if r.name_en.startswith('Wizard - Theurgy - '):continue
        if not select(r.name_en,r.source,r.name_cn.split(' - ')[-1]):missing.append((r.name_en,r.source,r.name_cn))
    for owner,source in [('Ranger (Ambuscade)','UARanger'),('Ranger (Revised)','UATheRangerRevised')]:
        select(owner,source,'伏击游侠（试验底盘）' if source=='UARanger' else '重制游侠（试验底盘）')
    for p,r in objects['class']+objects['subclass']:
        src=r['source']
        if not p.is_relative_to(PARTNER) or src in EXCLUDED:continue
        if not(meta.get(src,{}).get('partnered') or src in MORE):continue
        if src in MORE or meta.get(src,{}).get('partnered'):
            cl=r.get('className','');nm=r['name']
            if src=='KT-CLL' and (cl or nm)!='Warlord':continue
            if not cl and r.get('isReprinted') or r.get('isReprinted'):continue
            if (src,norm(cl),norm(nm)) in checks:continue
            if src=='GrimHollowPlayerPack' and any(x.cls==cl and norm(x.name)==norm(nm) and x.source=='GrimHollowPG24' for x in result.values()):continue
            s=select(cl+' - '+nm if cl else nm,src, '哀恸骑士' if src==DROPS else NAMES.get(nm,nm))
    # Legacy CN-only UA identity in the active project checklist.
    local={'Royal Blood (UA)':('王室之血',('预兆之血','先见之明','生命火星','鬼魂容器','生命源泉','塑造生命火星')),
           'Circle of the Stream (UA)':('溪泉结社',('额外戏法','魔水','结社法术','生命赠礼','抚慰之泉','治愈激流')),
           'Circle of the Beast (UA)':('猛兽结社',('动物伙伴','自然盟约','友伴荒野形态','物竞天择','二体一心'))}
    for name,src,cn in list(missing):
        owner,_,nm=name.partition(' - ')
        if nm not in local:continue
        shown,names=local[nm];p=next((ROOT/'DND2014_legacy').rglob('*'+shown+'*.html'))
        lines=[x.strip() for x in cn_text(p).splitlines() if x.strip()]
        pos=[lines.index(n) for n in names]+[len(lines)];feat=[]
        for n,start,stop in zip(names,pos,pos[1:]):
            entries=lines[start+1:stop];decl=re.search(r'(\d+)\s*级',' '.join(entries)[:170])
            lv=int(decl[1]) if decl else 3
            feat.append((lv,dict(name=n,level=lv,entries=entries)))
        rec={'name':nm,'source':src,'shortName':shown,'className':owner}
        k=f'{owner}/{nm}/{src}'
        result[k]=Subject(k,owner,nm,src,shown,'旧中文档案对照',p,rec,feat);missing.remove((name,src,cn))
    # Each existing cleric domain owns one distinct Wizard/Theurgy path.
    hub=next(p for p,r in objects['subclass'] if r['source']=='UAWizardRevisited' and r['name']=='Theurgy (UA)')
    for sub in list(result.values()):
        if sub.cls!='Cleric' or sub.base:continue
        k="Wizard/Theurgy/"+sub.name+"/"+sub.source
        result[k]=Subject(k,"Wizard","Theurgy — "+sub.name,"UAWizardRevisited","神圣奇术 · "+sub.cn,"UA 映射",hub,{"domain":sub.key},sub.features,20,'',sub.key,sub.book)
    # The choice of patron is exclusive for the career, including rite, initial and final arcana.
    prof=next(x for x in result.values() if x.cls=='Blood Hunter' and 'Profane Soul' in x.name)
    patrons=[k['name'] for lv,f in prof.features if f['name']=='Rite Focus' for k in f['entries'] if isinstance(k,dict) and 'name'in k]
    assert len(patrons)==9,patrons
    pcns=dict(zip(('The Archfey','The Celestial','The Fathomless','The Fiend','The Genie','The Great Old One','The Hexblade','The Undead','The Undying'),
        ('至高妖精','天界','深海意志','邪魔','巨灵','旧日支配者','咒剑','死灵','不朽者')))
    for patron in patrons:
        k=prof.key+'/'+patron
        result[k]=Subject(k,prof.cls,prof.name,prof.source,'渎魂圣约 · '+pcns[patron],prof.group,prof.path,prof.obj,prof.features,20,patron)
    result.pop(prof.key)
    return result,missing,removed
def export():
    subjects,missing,removed=catalogue()
    write('identities.csv',['身份','本职','名称','中文','来源','许可册','范围','截止级','分支','领域来源','源文','规则条数','原文指纹'],
        ((s.key,s.cls,s.name,s.cn,s.source,s.book,s.group,s.limit,s.branch,s.mapped,rel(s.path),len(s.features),sha([s.obj,s.features])) for s in subjects.values()))
    write('unresolved.csv',['英文','来源','中文'],missing)
    write('versions.csv',['旧身份','后继','依据'],removed)
    print('范围',len(subjects),dict(Counter(s.group for s in subjects.values())),'待核来源',missing)
    print('无特性正文',[(s.key,s.path.name) for s in subjects.values() if not s.features])
if __name__=='__main__':export()
