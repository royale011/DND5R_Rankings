"""Source-only roster, access and approach to the common scenario runner."""
from collections import defaultdict
from dataclasses import replace
from functools import cache,lru_cache
import gzip,hashlib,json,sqlite3,os
from pathlib import Path
from .core import CORE,REF,FIXED,LINKED,PAID,packed,tier
from .source_programs import register
from .source_world import compressed
from .store import ReplayRequired
from strength.resources.cold_cards import modules,options as build_options,inherited_core

SELECT=' [关联出版物·仅换燃烧之手]'
FLAGS=('life','everlasting','dauntless','command')

def split(who):
    for tag,variant in ((SELECT,'selective'),(LINKED,'related'),(PAID,'paid')):
        if who.endswith(tag):return who.removesuffix(tag),variant
    return who,'same'

class Cold:
    """All mutable products, e.g. generated worlds and training, belong to caller-owned work."""
    def __init__(self,work,*,publisher=False):
        self.publisher=publisher
        os.environ.setdefault('DND5R_SOURCE_ONLY_ROSTER','1')
        self.workspace=Path(work).resolve();self.workspace.mkdir(parents=True,exist_ok=True)
        self.runtime_cache=self.workspace/'programs';self.current=True;self.harvest_current=True;self.paid_grants_current=True
        self.meta=sqlite3.connect(':memory:')
        self.meta.executescript('CREATE TABLE executable(id,filename,sha256,compressed,PRIMARY KEY(id,filename));CREATE TABLE world(cohort PRIMARY KEY,data);')
        ss,self.exp,self.p,self.paid,*_=modules()
        from book_parents import register as register_shelves
        register_shelves()
        from books import paired_shelves
        self.names={};self.programs={};self.current_arm='mixed';self.plans={};self._training=False
        for k,s in ss.items():
            official=s.group in ('官方','EGW对照') and k in self.p.inputs.SUBJECTS
            md={'class_name':s.cls,'cap':s.limit,'official':official,'group':s.group,'book':s.book,'name':s.name,'base':s.base}
            self.names[k]=md
            if not official and True in paired_shelves(s):self.names[k+LINKED]=md
        self.names[REF]={'class_name':'Ref','cap':20,'official':True,'book':'','name':'Ref','base':True}
        self.names[FIXED]={**self.names['Bard'],'name':FIXED}
        for cls in self.paid.SHARES:self.names[cls+PAID]={**self.names[cls],'official':False,'name':cls+PAID}
        if 'Gunslinger/Spellslinger/ValdaGunslinger' in self.names:self.names['Gunslinger/Spellslinger/ValdaGunslinger'+SELECT]=self.names['Gunslinger/Spellslinger/ValdaGunslinger']
    def close(self):
        self.prepared_tuple.cache_clear();self.meta.close()
    def __enter__(self):return self
    def __exit__(self,*exc):self.close()
    def _cohort(self,who,lv):
        md=self.names[who];tier(lv)
        if lv>md['cap']:raise ValueError(('beyond printed level cap',who,lv,md['cap']))
        if self.publisher and who in CORE:return 1
        _,v=split(who);return 0 if md['official'] else 2 if v=='related' else 3 if v=='selective' else 1
    def _region(self,who,lv):
        from settings import fraction,families
        key,_=split(who)
        if key in (REF,FIXED) or key in CORE:return 'standard',0.
        region,_=families(key);return region or 'standard',fraction(key,lv)
    def ensure_world(self,co):
        if not self.meta.execute('SELECT 1 FROM world WHERE cohort=?',(co,)).fetchone():
            self.meta.execute('INSERT INTO world VALUES(?,?)',(co,compressed(co)))
    def ensure_program(self,label):
        key=label.split(':')[0]
        if key not in self.programs:self.programs[key]=register(self.meta,key)
        return self.programs[key]
    def nova_plan(self,who,lv):
        if self._training:return 'original'
        return self.plans.get((who,tier(lv),self.current_arm),'original')
    @lru_cache(maxsize=4096)
    def prepared_tuple(self,who,lv,win,stock,co,arm):
        ss,exp,p,paid,annotate,normalize,fix,*_=modules()
        key,variant=split(who);official=self.names[who]['official']
        def independent(c):
            return normalize(annotate(c,win),'on')
        def paid_baseline(cls):
            for label,w in exp.variants(cls,lv):
                c=exp.Card(cls,lv,p.WINDOWS[win],p.PRIMARY[stock],variant=label)
                for x,z in exp.paid_options(c):
                    raw=p.inputs.profile(z)
                    if c is not z:raw['paidFeat']=z.paid
                    yield float(w)*x,(independent(raw),)
        if variant=='paid':rows=paid_baseline(key)
        elif co and (key in CORE or key in (REF,FIXED)):
            # Direct uninvested comparison in the publisher's trial. The actual fourth
            # Bard is requested separately in cohort 0.
            key='Bard' if key==FIXED else key
            def ordinary():
                for v,w in exp.variants(key,lv) if key!=REF else [('标准',1)]:
                    yield float(w),(independent(inherited_core(exp.Card(key,lv,p.WINDOWS[win],p.PRIMARY[stock],variant=v),p)),)
            rows=ordinary()
        elif official:
            key='Bard' if who==FIXED else key
            share=paid.SHARES.get(self.names[who]['class_name'],0.) if who not in (REF,FIXED) else 0.
            arms=(('paid',1.),) if arm=='paid' and share else (('base',1.),) if arm in ('base','paid') or not share else (('base',1-share),('paid',share))
            rows=((w*prob,bodies) for a,prob in arms for w,bodies in build_options(key,lv,win,stock,paid=(a=='paid')))
        else:rows=build_options(key,lv,win,stock,variant=variant)
        buckets={};bodies={}
        for w,ps in rows:
            ids=[]
            for raw in ps:
                if key=='Wizard/Theurgy/Harvest Domain/CrookedMoon24' and 'Summer Winds' in raw.get('releasable',()):
                    from .source_preparations import adjust_harvest
                    raw=adjust_harvest(raw)
                s=hashlib.sha256(packed(raw).encode()).hexdigest();bodies[s]=raw;ids.append(s)
            k=tuple(dict.fromkeys(ids));buckets[k]=buckets.get(k,0.)+w
        if not buckets or abs(sum(buckets.values())-1)>1e-8:raise ValueError(('incomplete funded draws',who,lv,win,stock))
        return tuple({'profiles':tuple(bodies[q] for q in ks),'profile_keys':ks,'weight':w,'source':'printed-rules-and-growth'} for ks,w in buckets.items())
    def prepared(self,k,l,w,s,*,cohort):
        # barbs_early_alias.physical and barbs_fixed_integrate.apply_early
        # used the actual first seat before these subclasses came online.
        # Inherit its paid spell swap only. Keep the publisher's opponents,
        # samples, comparison seats and training seeds in one_packet.
        if cohort == 1 and l <= 2 and k not in (REF, FIXED):
            profile = self.names[k]
            base = profile['class_name']
            if (not profile['official'] and not profile['base']
                    and ((base == 'Wizard' and l == 2) or base == 'Sorcerer')):
                if self.paid.SHARES.get(base):
                    raise ReplayRequired({'identity': k, 'level': l,
                                          'reason': 'revalidate early funded seats'})
                return self.prepared_tuple(base, l, w, s, 0, 'base')
        arm=self.current_arm if cohort==0 and k not in (REF,FIXED) else 'base'
        return self.prepared_tuple(k,l,w,s,cohort,arm)
    def executable(self,key,lv):
        from parity_residual_choices import FOCUS,PATHS
        from parity_residual_final import evasion,mobility
        md=self.names[key];name,var=split(key);cls,form=md['class_name'],md['name']
        if cls=='Warlord' and md['book']=='KibblesWarlordPlayerPack':return 'warlord316'
        if cls=='Ranger (Ambuscade)':return 'ambuscade'
        if name=='Illrigger/Sanguine Knight/IllriggerRevised' and lv>=11:return 'incoming'
        if evasion(name,lv) or mobility(name,lv):return 'mobility'
        if lv>=min(FOCUS.get(cls,99),PATHS.get(form,99)) and (cls in FOCUS or cls in ('Psion','Illrigger','Pugilist','Blood Hunter') and form in PATHS):return 'residual'
        if (name=='Tamer/Splicer/HelianasGuidetoMonsterHunting' and lv>=7 or name=='Apothecary/Pathogenist/GuideDrakkenheim' and lv>=15):return 'specialist'
        return 'standard'
