"""Fixed published character sheets shared by the original duty, day and field engines."""
import sys,re,itertools,json,gzip
from collections import Counter,defaultdict
from dataclasses import dataclass,replace
from functools import cache,cached_property
from types import SimpleNamespace
from library import HERE,ROOT,TMP,CORE,catalogue,plain
TRIAL=HERE.parent/'tier-adventure-days/trial'
FIELD=TRIAL.parent/'field-trial'
sys.path.insert(0,str(TRIAL))
import inputs
from actor import Subject as OfficialCard,active_rules,parse_num
from cards import Card,SPELL,ATTR
from common import tier
from corpus import variants
from gear import PRIMARY,weights
from recon_cards import WINDOWS
from casting_book import base_subject,branches,slots,raw_table,numeric,grant_rows,mapped_level
from character_spells import loadout,spell_shelf,db
from mechanisms import mechanism_rows
from books import scope,VALDA
from equipment_books import feat_for,pick
import physiology as body
import parity_profiles as parity
from official_paid_choices import Paid,SHARES,TACTICAL,FEY,score_pair

def evidence_identity(key):
    return key.removesuffix(' [关联出版物]').removesuffix(' [已付款本职]')
def paid_baseline(cls):return cls+' [已付款本职]'

@cache
def spec(key):
    s=catalogue()[0][key]
    return SimpleNamespace(short=s.obj.get('shortName',s.name),file_class=s.cls.casefold().replace(' ',''),
                           record=s.obj,cls=s.cls,source=s.source,features=s.features,key=key)
@cache
def active(key,lv,mode):
    s=catalogue()[0][key]
    if s.group=='同书本职配对对照':
        return () if s.cls in CORE else active(base_subject(s.cls).key,lv,mode)
    from source_actions_audit import level_effects,choice_options
    result=[]
    for who in ([base_subject(s.cls).key,key] if not s.base and s.cls not in CORE else [key]):
        opts=choice_options(who,lv,mode)
        chosen={group:next((v for v in vs if str(v) in mode),vs[0]) for group,vs in opts.items() if vs}
        result.extend(level_effects(who,lv,mode,chosen))
    from source_actions_delta import effects
    result.extend(effects(key,lv))
    from source_actions_delta2 import effects as additional_effects
    result.extend(additional_effects(key,lv))
    from source_actions_delta3 import effects as remaining_effects
    result.extend(remaining_effects(key,lv))
    if s.cls=='Warlord':
        from warlord_rules import effects as warlord_effects
        published=warlord_effects(s.key if s.source=='KT-CLL' else base_subject('Warlord').key,lv)
        overrides={(r['name'],r['kind']) for r in published}
        result=[r for r in result if (r['name'],r['kind']) not in overrides]
        result.extend(published)
    if s.cls=='Psion' and s.source==parity.PSION_SOURCE:
        result=[r for r in result if r['name'] not in parity.REMOVED_PSION_MODES]
    if s.cls=='Blood Hunter' and lv>=10:
        result=[r for r in result if r['name']!='Dark Augmentation' or r['kind']!='speed']
        result.append(dict(name='Dark Augmentation',kind='speed',value=5,level=10))
    return tuple(result)
def mode_parts(s,lv):
    routes=parity.modes(s)
    if routes:return routes
    if s.cls=='Champion' and s.name=='Sharp-Shooter':return ('弓射',)
    if s.cls=='Apothecary' and lv>=11:
        from apothecary_formulas import CAREERS
        return tuple(CAREERS)
    if s.cls in body.SIDEKICKS:
        roles={'Expert Sidekick':('',),'Warrior Sidekick':('attacker','defender'),'Spellcaster Sidekick':('healer','mage','prodigy')}[s.cls]
        return tuple('/'.join(x for x in mode if x) for mode in itertools.product(roles,body.SIDE_CREATURES[s.cls]))
    if s.source=='UA2021MagesOfStrixhaven' and s.cls in ('Bard','Sorcerer') and lv>=14:return ('10先','14先')
    if s.cls=='Mystic':return ('灵能支援','灵能作战')
    if s.cls=='Tamer':return ('侦察','作战','支援')
    if s.name=='Spellslinger':return ('先铳术','兼修智力')
    if s.source=='UA2021MagesOfStrixhaven' and 'Lorehold' in s.name and lv>=3:
        choices=('10先','14先') if s.cls in ('Bard','Sorcerer') and lv>=14 else ('',)
        return tuple('/'.join(filter(None,(r,seq))) for r in ('healer','sage','warrior') for seq in choices)
    if s.source=='LoRDToB' and lv>=3:
        if s.name=='Renegade':return ('Sniper','Pistoleer')
        if s.name=='Wild Card':return ('Loaded Dice','Dragonchess','Playing Cards')
        if s.name=='Path of the Depths' and lv>=10:return ('Eyes of the Deep','Heart of the Deep','Soul of the Deep','Armor of the Deep','Arms of the Deep')
    return ('',)
@cache
def sourcespell_to_engine():
    """Known semantic bodies in the rules engines; legal access is checked per card."""
    from books import assets,optional_shelves
    lookup_books={book for s in catalogue()[0].values() for book in scope(s)|optional_shelves(s,True)}
    for book in sorted(lookup_books):
        for n,r in assets(book,'spell').items():
            if n not in SPELL and all(k in r for k in ('level','time','duration','range')):SPELL[n]=r
    return True
def att(c,key,default=0):
    if isinstance(key,int):return key
    return c.prof if key=='pb' else c.lv if key=='level' else c.prime if key=='prime' else c.stat(key) if key in ATTR else int(key) if str(key).isdigit() else default

@dataclass(frozen=True)
class PublishedCard(OfficialCard):
    related:bool=False
    @property
    def source(self):return catalogue()[0][self.key]
    @property
    def spec(self):return spec(self.key)
    @property
    def core(self):return self.cls in CORE
    @property
    def effects(self):return active(self.key,self.lv,self.mode)
    @property
    def book_feat(self):
        return '' if self.feat_at==4 else feat_for(self.source,self.lv,self.related,self.invest)
    @property
    def book_item(self):return pick(self.key,self.lv,self.stock,self.variant,self.related,self.invest,self.mode)
    @property
    def gear(self):
        from gear import package
        owned=package(self.cls,self.lv,self.stock,self.variant)
        return owned-{self.book_item['drop']} if self.book_item else owned
    @property
    def sheet_data(self):
        opts=branches(self.source)
        from source_actions_delta import maverick_prepared
        current=loadout(self.key,self.lv,self.mode,self.variant,opts[self.branch],self.prime,self.related,self.invest)
        from spell_growth import corrected
        from parity_careers import extra_spells
        return extra_spells(self,maverick_prepared(self,corrected(self,current)))
    @property
    def known(self):return self.sheet_data[0]
    @property
    def extra(self):
        _,always,free,expanded,book,can,once=self.sheet_data
        return (always|can,free,expanded,book)
    @property
    def slots(self):
        own=slots(self.key,self.lv,self.mode)
        return own or (Card.slots.fget(self) if self.core else ())
    @property
    def prime(self):
        if self.core:
            return self.stat(self.source.obj.get('spellcastingAbility') or {'Wizard':'int','Bard':'cha','Warlock':'cha','Sorcerer':'cha','Artificer':'int','Paladin':'cha','Rogue':'dex','Fighter':'dex','Barbarian':'str'}.get(self.cls,'wis'))
        if self.cls=='Tamer':return self.stat('cha')
        attribute=self.source.obj.get('spellcastingAbility')
        return self.stat(attribute if attribute in ATTR and not self.source.branch else body.casting_stat(self))
    def stat(self,key):
        if self.core:
            if self.book_feat:
                from cards import STATS,MAIN
                permitted=('str','dex') if self.book_feat=='Focused Critical' else ('int','wis','cha')
                prime=MAIN[self.cls]
                chosen=prime if prime in permitted else max(permitted,key=lambda a:STATS[self.cls][0][ATTR.index(a)])
                base,choices=STATS[self.cls];vals=list(base)
                for when,points in choices.items():
                    if self.lv<when:continue
                    inc=(ATTR.index(chosen),) if when==4 else (ATTR.index(prime),) if self.feat_at==when else points
                    for ix in inc:vals[ix]=min(24 if when==20 else 20,vals[ix]+1)
                return (vals[ATTR.index(key)]-10)//2
            return Card.stat(self,key)
        score=body.scores(self.cls,self.lv,self.mode,self.feat_at)[ATTR.index(key)]
        if self.cls=='Blood Hunter' and self.source.name=='Order of the Mutant' and self.lv>=3 and self.ready:
            potions=parity.profile(self)['mutagens']
            if (key=='dex' and 'Celerity' in potions) or (key=='int' and 'Sagacity' in potions):
                score+=3+int(self.lv>=11)+int(self.lv>=18)
        return (score-10)//2
    @property
    def hp(self):
        v=Card.hp.fget(self) if self.core else body.hp(self)
        return v+sum(att(self,e.get('value',1))*self.lv for e in self.effects if e['kind']=='hpLevel' and not e.get('condition'))
    @property
    def ac(self):
        base=Card.ac.fget(self) if self.core else body.armor(self)+sum(g in self.gear for g in ('cloak','ring'))
        if self.cls=='Warlord' and self.source.obj.get('shortName')=='Dancer' and self.lv>=3:
            base=10+self.stat('dex')+self.stat('cha')+sum(g in self.gear for g in ('cloak','ring'))
        for name,v in self.rule('armor'):
            add=sum(g in self.gear for g in ('cloak','ring'))
            form={'medium-shield':14+min(2,self.stat('dex'))+2,'heavy-shield':16+int(self.t>=2)+int(self.t>=3)+2,
                  'dance':10+self.stat('dex')+self.stat('cha'),'draconic':10+self.stat('dex')+self.stat('cha')}
            if v in form:base=max(base,add+form[v])
        return base+sum(parse_num(self,v) for _,v in self.rule('ac'))+(self.book_item['armor'] if self.book_item and self.book_item.get('holder','self')=='self' else 0)
    @property
    def speed(self):
        base=Card.speed.fget(self) if self.core else int(body.side_template(self)['speed']['walk']) if self.cls in body.SIDEKICKS else 30
        if self.cls=='Kindred' and 'Alacrity' in parity.profile(self)['feats']:base+=10
        if self.cls=='Blood Hunter' and self.source.name=='Order of the Mutant' and self.ready and 'Rapidity' in parity.profile(self).get('mutagens',[]):base+=10+5*int(self.lv>=15)
        if self.cls=='Illrigger' and self.source.name=='Shadowmaster' and self.lv>=11:base+=10
        if self.cls=='Messenger':base+=15 if self.lv>=10 else 10 if self.lv>=6 else 5
        if self.cls=='Warden' and self.lv>=9:base+=10
        return base+sum(e.get('value',0) for e in self.effects if e['kind']=='speed' and not e.get('condition'))
    @property
    def attacks(self):
        v=Card.attacks.fget(self) if self.core else body.weapon_attacks(self)
        return max(v,2 if self.rule('extraattack') else 1)
    @property
    def lay(self):return self.cls=='Paladin'
    def trained(self,k):
        base=Card.trained(self,k) if self.core else k in body.native_skills(self)
        return base or any(k in v.split(',') for _,v in self.rule('proficient')+self.rule('expert'))
    def expert(self,k):
        base=Card.expert(self,k) if self.core else body.extra_exp(self,k)
        if self.cls=='Illrigger' and self.source.name=='Hellspeaker' and self.lv>=3 and k=='Persuasion':return True
        return base or any(k in v.split(',') for _,v in self.rule('expert'))
    def save_mod(self,k):
        item=self.book_item['save'] if self.book_item and self.book_item.get('holder','self')=='self' else 0
        if self.core:return Card.save_mod(self,k)+item
        v=self.stat(k)+self.prof*(k in body.save_profs(self))+sum(g in self.gear for g in ('cloak','ring'))
        if self.cls=='Blood Hunter' and self.lv>=10 and k in ('str','dex','con'):v+=max(1,self.prime)
        return v+item
    @cached_property
    def rules(self):
        s=self.source;out=defaultdict(list)
        # Official domain clauses transfer at the explicit Wizard feature slots.
        if s.mapped and s.mapped in inputs.SUBS:
            from registry import RULES
            domain=catalogue()[0][s.mapped]
            gates={f['name']:l for l,f in domain.features}
            for n,op,val,choice,earliest in RULES.get(domain.key,()):
                if n not in gates or choice or op in ('armor','proficient','extraattack') and 'proficien' in n.lower():continue
                gl=mapped_level(s,gates[n],n)
                if self.lv>=max(gl,earliest) and gl<99:
                    out[op].append((n,val.replace('wis','int')))
        for e in self.effects:
            what=e['kind'];n=e['name'];limited=e.get('condition') or e.get('resource')
            skills=e.get('skills',[])
            if what in ('trained','expert') and not limited:
                limit=e.get('count',len(skills));sel=skills[:limit] if isinstance(limit,int) else []
                out['proficient' if what=='trained' else 'expert'].append((n,','.join(sel)))
            elif what in ('skillAdv','skillDie','skillFloor') and skills and e.get('condition','') in ('','active'):
                val=att(self,e.get('value',e.get('faces',1)),1)
                out[{'skillAdv':'skilladv','skillDie':'skilldie','skillFloor':'skillfloor'}[what]].append(
                    (n,','.join(skills)+'/'+str(val)+('!' if limited else '')))
            elif what=='terrain' and not limited:out['terrain'].append((n,e['terrain']))
            elif what=='move' and e.get('action') in ('bonus','passive') and not e.get('condition'):out['teleport'].append((n,str(e['range'])+('!' if limited else '')))
            elif what=='extraAttack':out['extraattack'].append((n,'2'))
            elif what=='saveAdv' and not e.get('condition'):
                targets=e.get('stats',[])+e.get('conditions',[])+(['spell'] if e.get('spell') else [])
                if targets:out['saveadv'].append((n,','.join(targets)+'/'))
        if self.cls=='Expert Sidekick' and self.lv>=14 or self.cls=='Treasure Hunter' and self.lv>=10:
            names=body.native_skills(self)
            out['skillfloor'].append(('Reliable Talent',','.join(sorted(names))+'/10'))
        return {k:tuple(dict.fromkeys(rows)) for k,rows in out.items()}
    def base_access(self,name,ritual=False):
        if self.cls=='Apothecary' and self.lv>=11:
            from apothecary_formulas import formula_choices,formula_shelf
            selected=formula_choices(self.lv,self.mode)
            if name in selected:return '进阶配方'
            if self.window==WINDOWS[3] and formula_shelf().get(name) in selected.values():
                return '长休换一配方'
        _,added,free,expanded,book,cans,once=self.sheet_data
        if self.cls=='Tamer' and self.lv>=2 and self.ready:
            from source_actions_companions import companion_choice,spell_shelf as pet_shelf
            if name in pet_shelf(*companion_choice(self.lv,self.mode),self.lv):return '在场同伴法术'
        if name in free:return '子职免槽'
        if name in once:return '限次花槽'
        if name in added or name in cans:return '常备'
        if self.source.mapped and self.cls=='Wizard':
            if name in self.known:return '常备'
            if name in book:
                if ritual and SPELL.get(name,{}).get('meta',{}).get('ritual'):return '书中仪式'
                if self.window==WINDOWS[3] or self.window==WINDOWS[2] and self.lv>=5:return '换备'
            if name in ('Wish','Fireball','Cure Wounds') or name in SPELL and SPELL[name]['level']>0:return ''
        if name in self.known:return '常备'
        if self.core:
            v=Card.base_access(self,name,ritual)
            if v:return v
        if self.window==WINDOWS[3] and self.source.obj.get('preparedSpellsChange',base_subject(self.cls).obj.get('preparedSpellsChange'))=='restLong':
            r=spell_shelf(self.key,self.mode,self.related).get(name)
            if r and 0<r['level']<=self.rank:return '换备'
        return ''
    def ordinary_strike(self,near):
        from mechanics import dice,hit,compress,ONE
        w=weapon_sheet(self,near);h,k=hit(self,w['hit'],w.get('edge',0));at=self.attacks
        n,d,f=w['dice'],w['die'],w['flat']
        dist=compress([(0,1-h)]+[(r,p*(h-k)) for r,p in dice(n,d,f)]+[(r,p*k) for r,p in dice(n*2,d,f)])
        return dist,at,w['name']
    def access(self,name,**kwargs):
        from dpr.resource_matrix.model import spell_data
        if name not in spell_data() and not self.permits_book_spell(name):return ''
        normal=super().access(name,**kwargs)
        if normal:return normal
        if self.intervention and kwargs.get('scarce',True) and kwargs.get('intervention',True) and self.permits_book_spell(name):
            from books import book_spells,optional_shelves
            spell=db(self.key,self.related).get(name)
            if spell and spell['level']<=5 and spell['time'][0]['unit']!='reaction' and (
                    name in self.extra[0] or any(name in book_spells(b,'Cleric') for b in optional_shelves(self.source,self.related))):
                return '神圣干预'
        if kwargs.get('scarce',True) and self.book_item and name in self.book_item['spell']:return '同书物品充能'
        return ''
    def permits_book_spell(self,name):
        from books import assets,optional_shelves
        if name in self.known or any(name in group for group in self.extra):return True
        return any(name in assets(b,'spell') for b in optional_shelves(self.source,self.related))
    def wake_option(self,dist):
        if self.cls=="Illrigger" and self.lv>=6 and dist<=5:
            from body_pools import class_pack
            if class_pack(self)["conduit"]>=2 and self.hp>20:
                from mechanics import R
                return R(1,"炼狱导管触及濒死者，支付两颗 d10 及等量自身生命")
        if dist<=5 and 'Flawed Reconstruction' in self.known and self.rank:
            from mechanics import R
            return R(1,'残缺重构触及倒地同伴')
        if dist<=15 and self.permits_book_spell('Summer Winds') and self.access('Summer Winds'):
            from mechanics import R
            return R(1,'夏风，合格圆锥内的一名倒地盟友')
        return super().wake_option(dist)
    def movement_options(self,resource):
        options=list(super().movement_options(resource))
        if resource and self.cls=="Illrigger":
            from parity_utility import field_options
            for rule in field_options(self):
                if rule["task"]=="selfTeleport":options.append((self.speed+rule["feet"],rule["feature"]))
                if rule["task"]=="personalFlight":options.append((rule["feet"],rule["feature"]))
        if resource and self.cls=="Pugilist" and self.lv>=2:
            options.append((2*self.speed,"付出一点 Moxie 以附赠动作疾走"))
        return options
    def save_options(self,attr,dc,reason,limited_use):
        from mechanics import R
        options=list(super().save_options(attr,dc,reason,limited_use))
        if not self.core:
            from parity_probe_rules import saving_options
            options.extend(R(p,n) for p,n in saving_options(self,attr,dc,reason,limited_use))
        return options
def weapon_sheet(c,near):
    if c.core:return {}
    l=c.lv;cls=c.cls
    mod=c.stat(body.attack_stat(c)) if near else c.stat('dex')
    n=1;overkill=False;mastery='';die=body.SHEETS[cls][4] if cls in body.SHEETS else 6
    flat=mod;hit=mod+c.prof;edge=0;crit=20;name='熟练近战武器' if near else '熟练远程武器'
    if cls=='Warlord':
        martial=any(lv<=l and 'martial weapons' in plain(f.get('entries',[])).lower() for lv,f in c.source.features if not c.source.base)
        name,die=('Rapier',8) if near and martial else ('Dagger',4) if near else ('Light Crossbow',8)
    if cls in ('Blood Hunter','Illrigger','Magus','Monster Hunter','Gunslinger'):
        dex=body.attack_stat(c)=='dex'
        if near:name,mastery=('Rapier','Vex') if dex else ('Longsword','Sap')
        elif dex:name,mastery='Longbow','Slow'
        else:name,mastery='Javelin','Slow'
    if cls in body.SIDEKICKS:
        return body.side_weapon(c,near)
    if cls=='Gunslinger' and (not near or c.source.name=='Pistolero' and l>=3):
        from books import assets
        guns=[g for g in assets('ValdaGunslinger','baseitem').values() if g.get('firearm') and g.get('dmg1')]
        fixed=next((g for g in guns if g['name']=='Revolver'),None) if c.source.name=='Pistolero' and l>=3 else None
        fixed=fixed or next((g for g in guns if g['name']=='Musket'),None) or next((g for g in guns if g['name']=='Pistol'),None)
        if fixed:
            m=re.fullmatch(r'(\d+)d(\d+)',fixed['dmg1']);n,die=map(int,m.groups());name=fixed['name']
            firearm=any(x.split('|')[0]=='GC:VSS-F' for x in fixed.get('property',[]))
            mastery=(fixed.get('mastery') or [''])[0].split('|')[0]
            flat=0 if firearm and l<11 else c.stat('dex')
            overkill=l>=11 and not firearm
            hit=c.stat('dex')+c.prof
        hit+=2
        if l>=2:crit=17 if l>=17 else 18 if l>=9 else 19
    if cls=='Monster Hunter' and l>=5:hit+=c.stat('int');flat+=c.stat('int')
    if cls=='Pugilist' and near:
        from body_pools import dice_value
        n,die=dice_value(raw_table(base_subject(cls),l,'Fisticuffs'));name='Fisticuffs'
    if not near and cls in ('Champion','Captain','Pugilist','Illrigger') and c.stat('str')>c.stat('dex'):
        if c.stat('str')-c.stat('dex')>=4:mod=c.stat('str');hit=mod+c.prof;flat=mod;edge=-1;die=6;name='远投标枪'
        else:die=6
    w=dict(name=name,hit=hit,dice=n,die=die,flat=flat,edge=edge,crit=crit,range=5 if near else 80,overkill=overkill,mastery=mastery)
    parity.apply_weapon(c,near,w)
    return w

@dataclass(frozen=True)
class PurchasedPublication(Paid,PublishedCard):
    paid:str=''
    mods:tuple=()

def paid_options(c):
    from official_paid_choices import paid_card
    from dataclasses import fields
    share=SHARES.get(c.cls,0)
    if not share:return ((1.,c),)
    if isinstance(c,PublishedCard):
        if c.cls!='Bard':
            if c.lv<4 or c.book_feat or c.feat_at==4:return ((1.,c),)
            from cards import STATS
            if max(STATS[c.cls][0][0],STATS[c.cls][0][1])<13:return ((1.,c),)
            old,new=score_pair(c.cls,c.lv,c.feat_at,'',False)
            before=tuple(c.stat(a) for a in ATTR)
            if before!=old:raise ValueError(('4级专长属性须单独核实',c.key,c.variant,before,old))
            option=TACTICAL;mods=new
        else:
            from cards import STATS
            if STATS[c.cls][0]!=(8,14,14,10,12,17):return ((1.,c),)
            option=FEY;mods=()
        alt=PurchasedPublication(**{f.name:getattr(c,f.name) for f in fields(PublishedCard)},paid=option,mods=mods)
    else:alt=paid_card(c)
    return ((1-share,c),(share,alt)) if alt is not c else ((1.,c),)
@cache
def cards(key,lv,related=False):
    s=catalogue()[0][key]
    choices=tuple(variants(s.cls,lv)) if s.cls in CORE else (('标准',1),)
    modes=mode_parts(s,lv);split=branches(s)
    # Patients and areas of the same book use the same locked spell choices for
    # the day. Compare a printed-list character and a character investing in the book.
    invest_opts=((True,1.),)
    if s.cls in CORE and s.book not in ('XPHB','PHB','EFA','TCE') and lv>=3:
        makes_choices=bool(grant_rows(key) or spell_shelf(key,'',related) or s.mapped or feat_for(s,lv,related,True))
        if makes_choices:
            share=(1/3 if s.cls in ('Fighter','Rogue','Cleric','Druid') else 1/4) if s.book in VALDA else .5
            invest_opts=((False,1-share),(True,share))
    result=[]
    for (v,w),m,b,(use,p) in itertools.product(choices,modes,range(len(split)),invest_opts):
        c=PublishedCard(s.cls,lv,variant=v,key=key,mode=m,branch=b,invest=use,related=related)
        for part,sheet in paid_options(c) if not s.base or s.group=='同书本职配对对照' else ((1.,c),):
            branch_weight=parity.weight(s,m)
            result.append((float(w)*p*part*(branch_weight if branch_weight is not None else 1/len(modes))/len(split),sheet))
    return tuple(result)

