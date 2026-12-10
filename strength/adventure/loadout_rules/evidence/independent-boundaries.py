import os
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import json
from copy import deepcopy
from validate import Rules, Invalid, Unknown, DeclaredWindowLedger, DeclaredRitualCaster, origin_package, legacy_origin
r=Rules(os.environ.get('DND_RULE_SOURCE_ROOT','/tmp/native-spell-loadout-rules/repo'))
p={'allowed_books':['XPHB','EFA'],'sample_date':'2026-12-10'}
out=[]
def check(name,fn,error=None):
 try:value=fn()
 except Exception as exc:
  if error is None or not isinstance(exc,error):raise
  out.append({'case':name,'status':type(exc).__name__,'reason':str(exc)});return
 if error:raise AssertionError(name+' unexpectedly accepted')
 out.append({'case':name,'status':'accepted-within-declared-scope','value':value})
def raw_list(cls,rank):
 return sorted(s['name']+'|'+s['source'] for s in r.spells.values() if s['level']==rank and any(
  c['name']==cls and c['source']=='XPHB' for c in r.memberships[s['source']][s['name']]['class']))
# Build from printed source deltas, independently of opportunity()/test helpers.
bard_cap=r.records['5etools-src/data/class/class-bard.json#/class/1']['object']['preparedSpellsProgression']
def bard10():
 pool=raw_list('Bard',1);events=[];cursor=0
 for lv in range(1,11):
  n=bard_cap[lv-1]-(bard_cap[lv-2] if lv>1 else 0)
  events.append({'id':f'b{lv}','level':lv,'add':pool[cursor:cursor+n]});cursor+=n
 events[-1]['add']=['sHiElD|xphb'];events[-1]['replace']=[{'old':events[0]['add'][0].upper(),'new':'bLeSs|xphb'}]
 return events
check('Bard10 two legal low-level external selections',lambda:r.history('Bard',bard10(),p,closed_sources=True))
bad=bard10();bad[-1]['replace'].append({'old':bad[0]['add'][1],'new':'Counterspell|XPHB'})
check('Bard10 third ordinary external choice rejected',lambda:r.history('Bard',bad,p,closed_sources=True),Invalid)
check('Bard12 flat capacity still permits only the replacement',lambda:r.opportunity('Bard',11,12))
book=[];pool=raw_list('Wizard',1);i=0
for lv in range(1,11):
 n=6 if lv==1 else 2
 choices=pool[i:i+n] if lv<9 else (['Cloudkill|XPHB','Cone of Cold|XPHB'] if lv==9 else ['Teleportation Circle|XPHB','Wall of Force|XPHB'])
 if lv<9:i+=n
 book.append({'id':f'w{lv}','level':lv,'add':choices})
check('Wizard10 free book has four real fifth-level choices',lambda:r.history('Wizard',book,p,track='free-book',closed_sources=True))
early=deepcopy(book);early[7]['add'][0]='Cloudkill|XPHB'
check('Wizard8 cannot preload the fifth-level choice',lambda:r.history('Wizard',early,p,track='free-book',closed_sources=True),Invalid)
# Independent sources can consume their own quota at the same group event.
ids={'p':{'actor':'pal','rule_id':'XPHB.paladin.ordinary'},'r':{'actor':'rng','rule_id':'XPHB.ranger.ordinary'}}
l=DeclaredWindowLedger(r,ids)
for inst,actor in [('p','pal'),('r','rng')]:
 check('group LR independent actor '+actor,lambda inst=inst,actor=actor:l.claim(ids[inst]['rule_id'],inst,{'id':'group1','actor':actor,'kind':'long-rest-finished'},1,class_level=5))
mi='XPHB.feat.magic-initiate';l=DeclaredWindowLedger(r,{'cleric':{'actor':'pc','rule_id':mi},'wizard':{'actor':'pc','rule_id':mi}})
e={'id':'character7','actor':'pc','kind':'character-level-gained','before':6,'after':7}
for inst in ['cleric','wizard']:check('separately declared MI instance '+inst,lambda inst=inst:l.claim(mi,inst,e,1))
check('same MI instance cannot claim again',lambda:l.claim(mi,'cleric',e,1),Invalid)
check('unknown other prepared print is not silently absent',lambda:r.tome(['Guidance|XPHB','Mage Hand|XPHB','True Strike|XPHB','Detect Magic|XPHB','Find Familiar|XPHB'],['Unknown spell|TCE'],p,other_sources_complete=True,book_created_at_rest_end=True),Unknown)
check('MS pool alone does not unlock a Wizard-only scroll',lambda:r.bard_scroll_route('Shield|XPHB',p,prepared_via_secrets=[]),Invalid)
check('shared Cleric/Wizard scroll copying is allowed at Wizard1',lambda:r.scroll_copy_plan('Detect Magic|XPHB',1,p,source_scroll_present=True))
check('combined high slots do not change declared Wizard1 rank',lambda:r.scroll_copy_plan('Fireball|XPHB',1,p,source_scroll_present=True),Invalid)
check('explicit forbidden book rejected even when already published',lambda:r.spell('Shield|XPHB',{'allowed_books':['PHB'],'sample_date':'2026-12-10'}),Invalid)
check('publication before sample is not enough without a whitelist',lambda:r.spell('Shield|XPHB',{'sample_date':'2026-12-10'}),Unknown)
check('rest preparation history remains unimplemented',lambda:r.history('Artificer',[{'id':'a1','level':1,'add':['Cure Wounds|XPHB','Grease|XPHB']}],p,closed_sources=True),Unknown)
print(json.dumps({'scope':'declaration checks only; no acquisition/rest/IO proof','checks':out},ensure_ascii=False,indent=2))
