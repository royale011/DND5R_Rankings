"""Build identical party resources and source-legal public profiles, retaining each actual publication's level cap."""
from functools import cache
from collections import Counter
from dataclasses import replace
from concurrent.futures import ProcessPoolExecutor
import argparse,gzip,json,os,sys
from characters import *
from spell_actions import for_spell
from reference_fixtures import load_fixed
from library import write,sha,load,stable
from books import assets,optional_shelves,paired_shelves
LEGACY=ROOT/'tmp/tier-adventure-days'
def readzip(p):return json.loads(gzip.decompress(p.read_bytes()))
def writezip(p,v):
    import tempfile
    data=gzip.compress(json.dumps(v,ensure_ascii=False,separators=(',',':')).encode(),compresslevel=3,mtime=0)
    p.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as f:
        f.write(data);tmp=Path(f.name)
    os.replace(tmp,p)
from pathlib import Path
@cache
def normal(cls,lv,variant,window,stock):
    return inputs.profile(Card(cls,lv,window,stock,variant=variant))
@cache
def spellmetadata(key,lv,mode,related,variant,branch,invest):
    s=catalogue()[0][key]
    c=PublishedCard(s.cls,lv,key=key,variant=variant,mode=mode,branch=branch,related=related,invest=invest)
    chosen,always,free,expanded,book,cans,once=c.sheet_data;data=db(key,related);shelf=spell_shelf(key,mode,related)
    profile_book=optional_shelves(s,related)
    custom={n:r for n,r in data.items() if r['source'] in profile_book and (n in shelf or n in always|free|cans|once)}
    flex=set()
    if s.cls in ('Cleric','Druid','Paladin','Ranger','Artificer') or base_subject(s.cls).obj.get('preparedSpellsChange')=='restLong':
        flex={n for n,r in custom.items() if 0<r['level']<=c.rank}
        if not c.core:flex.update(n for n,r in shelf.items() if c.rank>=r['level']>0)
    if s.cls=='Wizard':flex.update(n for n in book if n in data and data[n]['level']<=c.rank)
    fixed=set(always)|set(free)|set(cans)|set(once)
    attacks=[]
    for n in sorted(set(chosen)|fixed|flex):
        sp=data.get(n)
        if not sp:continue
        if sp['source'] not in profile_book and c.core:continue
        if (x:=for_spell(n,sp['source'])):attacks.append(x)
    return chosen,sorted(fixed),sorted(free),sorted(flex),sorted(book),sorted(once),attacks
def raw_profile(c):
    from body_pools import class_pack
    chosen,added,free,flex,book,once,attacks=spellmetadata(c.key,c.lv,c.mode,c.related,c.variant,c.branch,c.invest)
    if c.core:
        row=dict(normal(c.cls,c.lv,c.variant,c.window,c.stock))
        row['skillTraits']=list(row['skillTraits'])
    else:
        row=dict(cls=c.cls,level=c.lv,pb=c.prof,gear=sorted(c.gear),flags={},skillTraits=[],ritual=[],free=[],arcanum=[],mastery=[],known=[],flex=[],
                 releasable=[],shortBook=[],longBook=[],readyDI=False,greater=False,lay=False,inspire=0,stored='',mode='',evocation=False)
    if not c.core:known=set(chosen)
    else:
        base=Card(c.cls,c.lv,c.window,c.stock,variant=c.variant)
        known=set(row['known'])-set(base.known)
        known.update(chosen)
    known.update(added)
    releasable=[n for n in chosen if n not in added]
    if c.source.mapped:
        old=list(row['ritual']);row['ritual']=[n for n in old if n in book]
        row['shortBook']=[];row['longBook']=[];row['flex']=[]
    row.update(short=c.spec.short if not c.source.base and c.lv>=3 else '',known=sorted(known),free=sorted(set(row['free'])|set(free)),releasable=releasable,
               prepCapacity=len(chosen),shortBook=sorted(set(row['shortBook'])|(set(flex) if c.cls=='Wizard' and c.lv>=5 else set())),
               longBook=sorted(set(row['longBook'])|set(flex)),flex=sorted(set(row['flex'])|set(flex)),mode=c.mode,
               hp=c.hp,ac=c.ac,dc=c.dc,speed=c.speed,pb=c.prof,stat=[c.stat(a) for a in ATTR],save=[c.save_mod(a) for a in ATTR],
               atts=c.attacks,prime=c.prime,slots=c.slots,gear=sorted(c.gear),trained=sorted(n for n in inputs.SKILLS if c.trained(n)))
    row['skills']=[c.mod(n,a) if n!='Tools' else c.stat('dex')+c.prof*int(c.cls in ('Artificer','Rogue','Treasure Hunter','Expert Sidekick'))+5*int('gloves'in c.gear) for n,a in inputs.SKILLS.items()]
    row['flags']={k:sorted({v for _,v in terms}) for k,terms in c.rules.items()}
    for k in ('skillfloor','skilldie','skilladv'):
        for n,v in c.rule(k):
            skills,amount=v.rsplit('/',1)
            row['skillTraits'].append((k,n,skills.split(','),parse_num(c,amount.rstrip('!')),amount.endswith('!')))
    if c.cls=='Wizard':row['ritual']=sorted(set(row['ritual'])|{n for n in book if SPELL.get(n,{}).get('meta',{}).get('ritual')})
    ch=class_pack(c)
    if ch.get('petSpells'):
        row['known']=sorted(set(row['known'])|set(ch['petSpells']))
    row['publication']=dict(rules=list(c.effects),rays=attacks,conditionalSlot=once,
        chassis=ch,weapon=[] if c.core else [weapon_sheet(c,False),weapon_sheet(c,True)],
        pact=c.cls in ('Apothecary','Warlock') or bool(c.source.branch),source=c.source.source,
        form=c.source.name,patron=c.source.branch,loadout=c.mode,feat=c.book_feat,equipment=c.book_item,
        innateKnown=sorted(set(chosen)|set(added)),cantrip=sorted(c.sheet_data[5]))
    from parity_profiles import profile as parity_profile
    card_parity=parity_profile(c)
    if card_parity:
        card_parity=dict(card_parity)
        if c.cls=='Psion':
            known=set(chosen)|set(added)|set(c.sheet_data[5])
            verified=db(c.key,c.related)
            card_parity['psionSpells']={n:{'school':verified[n]['school'],'level':verified[n]['level']} for n in sorted(known) if n in verified}
            card_parity['shapeCircletGP']=1500 if c.lv>=17 and c.mode=='变形' and c.stock!='无相关配发' else 0
        if c.cls=='Blood Hunter' and card_parity.get('mutagens'):
            card_parity['mutagensPreActive']=card_parity['mutagens'] if c.ready else []
            card_parity['scoreBeforeMutagen']=list(body.scores(c.cls,c.lv,c.mode,c.feat_at))
        if c.cls=='Magus' or c.cls=='Spellcaster Sidekick':
            verified=db(c.key,c.related)
            card_parity['classSpellSchools']={n:verified[n]['school'] for n in sorted(set(chosen)|set(added)|set(c.sheet_data[5])) if n in verified}
        if c.cls=='Pugilist' and c.lv>=3 and c.source.name=='Dog and Hound':
            con=c.stat('con');item=c.book_item or {}
            armor=item.get('armor',0) if item.get('holder')=='hound' else 0
            save=item.get('save',0) if item.get('holder')=='hound' else 0
            bonus=item.get('hit',0) if item.get('holder')=='hound' else 0
            card_parity['hound']={'name':'Hound','type':'beast','speed':40,'hp':5+5*c.lv,'ac':12+con+armor,
                'hit':c.prof+con+bonus,'dice':2,'die':4,'flat':2+con+bonus,'saveBonus':save,'dc':8+c.prof+con}
        row['publication']['parity']=card_parity
    if c.source.name=='Maverick':
        from source_actions_delta import prototype_loadout
        row['publication']['prototypes']=prototype_loadout(c.lv,c.known)
    if c.cls=='Warlord' and c.source.obj.get('shortName')=='Dancer' and c.lv>=3:
        row['publication']['warlordUnarmored']=True
        row['publication']['warlordLightWeapon']=dict(hit=c.prof+c.stat('dex'),dice=1,die=4,flat=c.stat('dex'),type='piercing',crit=20)
    if getattr(c,'paid',''):
        row['paidFeat']=c.paid
        if c.paid==FEY:row['known']=sorted(set(row['known'])|{'Guidance','Druidcraft'})
    if any(e.get('kind')=='concentration' and e.get('maximum')==2 for e in c.effects):
        row['publication']['moonList']=sorted({n for _,kind,n in grant_rows(c.key,branches(c.source)[c.branch]) if kind in ('always','list','free')}|{'Eclipse of Ill Omen'})
    if c.cls=='Apothecary':
        from apothecary_formulas import formula_profile
        row['fullLongPreparation']=True
        if c.lv>=11:
            row['formulaBook']=formula_profile(c.lv,c.mode)
            row['arcanum']=sorted(row['formulaBook']['chosen'])
            row['known']=sorted(set(row['known'])|set(row['arcanum']))
    if c.key=='Magus/Arcane Order/Magus2024' and c.lv>=7:
        from arcane_order_surge import rule_names
        row['publication']['magusSurge']=rule_names(row,c.lv,grant_rows(c.key),db(c.key,c.related))
    return row
def targets_for(lv,want):
    if want==['@updates']:
        from book_updates import selected
        group=selected()
        return [k for k in group if catalogue()[0][k].limit>=lv]
    if want and any(k.startswith('base:@shelf/') for k in want):
        from book_parents import register
        register()
    if want in (['@shelf'],['@books']):
        from book_parents import register
        mapping,virtual=register();ss=catalogue()[0]
        needed={k.removesuffix(' [关联出版物]') for k in mapping.values()}
        if want==['@books']:
            from late_book_cases import reasons
            needed.update(reasons(lv))
        return [k for k,s in ss.items() if k in needed and k not in CORE and s.limit>=lv]
    ss=catalogue()[0]
    return [k for k,s in ss.items() if s.limit>=lv and (k in want if want else s.group not in ('官方','EGW对照','同书本职配对对照'))]
def prepare_level(args):
    lv,keys,destination=args;sourcespell_to_engine();out=Path(destination)
    old=load_fixed(f'level-{lv}.json.gz')
    profiles=[];positions={};families={};ss=catalogue()[0]
    def add(item):
        key=stable(item);idx=positions.get(key)
        if idx is None:idx=len(profiles);profiles.append(item);positions[key]=idx
        return idx
    for k in ('Ref',*CORE):
        families[k]=[[[[[add(old['profiles'][i]) for i in ids],q] for ids,q in draw] for draw in stock] for stock in old['families'][k]]
    # Keep the reference Bard and the 13 gate comparators as the locked
    # reference seats. A distinct key measures the paid central chassis for
    # the subclass/parent difference; it is never an extra ranked subject.
    for cls in SHARES:
        family=[]
        for win in WINDOWS:
            sets=[]
            for stock in PRIMARY:
                dist=Counter()
                for var,w in variants(cls,lv):
                    c=Card(cls,lv,win,stock,variant=var)
                    for share,candidate in paid_options(c):
                        raw=inputs.profile(candidate) if candidate is not c else dict(normal(cls,lv,var,win,stock))
                        if candidate is not c:raw['paidFeat']=candidate.paid
                        dist[add(raw)]+=float(w)*share
                sets.append([[[idx],share] for idx,share in dist.items()])
            family.append(sets)
        families[paid_baseline(cls)]=family
    for k in targets_for(lv,keys):
        s=ss[k]
        for related in paired_shelves(s):
            name=k+(' [关联出版物]' if related else '')
            if lv<3 and (not s.base or s.group=='同书本职配对对照') and s.cls in CORE and not any(g<3 for g,f in s.features if 'feature' not in f['name'].lower() and s.source=='UARanger'):
                families[name]=families.get(paid_baseline(s.cls),families[s.cls]);continue
            if lv<3 and not s.base and s.cls not in CORE and base_subject(s.cls).key in families and not s.branch:
                families[name]=families[base_subject(s.cls).key];continue
            fam=[]
            for window in WINDOWS:
                sets=[]
                for stock in PRIMARY:
                    choices=Counter()
                    for w,c in cards(k,lv,related):
                        profile=raw_profile(replace(c,window=window,stock=stock))
                        choices[add(profile)]+=w
                    if abs(sum(choices.values())-1)>1e-7:raise ValueError((k,lv,choices))
                    sets.append([[[idx],w] for idx,w in choices.items()])
                fam.append(sets)
            families[name]=fam
    import hashlib
    doc=dict(lv=lv,profiles=profiles,families=families,gearWeights=old['gearWeights'])
    writezip(out/f'level-{lv}.json.gz',doc)
    print(f'L{lv}: {len(families)} subjects, {len(profiles)} fixed profiles',flush=True)
def expanded_world(w):
    sourcespell_to_engine()
    for n,sp in SPELL.items():
        if n in w['spells']:continue
        w['spells'][n]=dict(level=sp['level'],conc=any(x.get('concentration') for x in sp['duration']),ritual=bool(sp.get('meta',{}).get('ritual')),time=sp['time'][0],
                            source=sp['source'],material=sp.get('components',{}).get('m'))
    from cards import native
    w['clericList']=sorted(n for n in SPELL if n in inputs.SPELL_NAMES and native('Cleric',n))
    from setting_threats import attach
    attach(w)
    from spell_permissions import attach as attach_permissions
    attach_permissions(w)
    return w

def world(out):
    w=expanded_world(load_fixed('world.json.gz'))
    writezip(out/'world.json.gz',w)
    from dpr.resource_matrix.model import targets,LANES
    (out/'targets.json').write_text(json.dumps({lv:{x:targets()[lv,x] for x in LANES} for lv in range(1,21)},separators=(',',':')),'utf8')
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--keys',nargs='+');a.add_argument('--levels',nargs='+',type=int,default=list(range(1,21)));a.add_argument('--workers',type=int,default=4)
    a.add_argument('--output',type=Path,default=TMP/'current');q=a.parse_args();world(q.output)
    tasks=[(lv,q.keys,q.output) for lv in q.levels]
    if q.workers==1:
        for t in tasks:prepare_level(t)
    else:
        with ProcessPoolExecutor(q.workers) as pool:list(pool.map(prepare_level,tasks))
