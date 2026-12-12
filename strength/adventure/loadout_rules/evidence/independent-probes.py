import os
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import json
from validate import Rules, DeclaredRitualCaster, DeclaredWindowLedger
r=Rules(os.environ.get('DND_RULE_SOURCE_ROOT','/tmp/native-spell-loadout-rules/repo'))
p={'allowed_books':['XPHB','EFA'],'sample_date':'2026-12-10'}
rows=[]
def canonical(uid):
 s=r.spell(uid,p);return s['name']+'|'+s['source']
def run(name,fn):
 try:rows.append({'case':name,'result':fn(),'accepted':True})
 except Exception as e:rows.append({'case':name,'accepted':False,'error':type(e).__name__+': '+str(e)})
def duplicate_history():
 xs=['Healing Word|XPHB','healing word|XPHB','HEALING WORD|XPHB','Healing Word|xphb']
 out=r.history('Bard',[{'id':'Bard1','level':1,'add':xs,'replace':[]}],p,closed_sources=True)
 return {'nominal_count':len(out['choices']),'canonical_count':len(set(map(canonical,out['choices']))),'status':out['status']}
run('four Bard positions all resolve to one spell',duplicate_history)
run('Tome accepts one cantrip under three letter-case spellings',lambda:r.tome(['Guidance|XPHB','guidance|XPHB','GUIDANCE|xphb','Detect Magic|XPHB','Find Familiar|XPHB'],[],p,other_sources_complete=True,book_created_at_rest_end=True))
run('Tome fails to exclude differently cased known Guidance',lambda:r.tome(['Guidance|XPHB','Mage Hand|XPHB','True Strike|XPHB','Detect Magic|XPHB','Find Familiar|XPHB'],['guidance|xphb'],p,other_sources_complete=True,book_created_at_rest_end=True))
def duplicate_rituals():
 s=DeclaredRitualCaster(r,['Detect Magic|XPHB','detect magic|XPHB','DETECT MAGIC|xphb','Identify|XPHB'],p,character_level=12,ability_scores={'int':13})
 return {'nominal_count':len(s.choices),'canonical_count':len(set(map(canonical,s.choices)))}
run('Ritual Caster fills PB4 with only two distinct spells',duplicate_rituals)
def level21():
 s=DeclaredRitualCaster(r,['Detect Magic|XPHB','Identify|XPHB','Find Familiar|XPHB','Comprehend Languages|XPHB','Alarm|XPHB','Unseen Servant|XPHB'],p,character_level=20,ability_scores={'int':13})
 out=s.advance_level({'id':'c21','reason':'character-level-progression','before_level':20,'after_level':21},"Tenser's Floating Disk|XPHB")
 return {'after_level':s.level,'pb':s.pb,**out}
run('normal character progression invents level21 PB7 ritual choice',level21)
def level21window():
 rid='XPHB.wizard.memorize';s=DeclaredWindowLedger(r,{'wiz':{'actor':'pc','rule_id':rid}})
 return s.claim(rid,'wiz',{'id':'rest1','actor':'pc','kind':'short-rest-finished'},1,class_level=21)
run('Wizard21 source rest window accepted while model excludes it',level21window)
run('Wizard21 model baseline correctly rejects',lambda:r.model('Wizard',21))
sp=r.spell('Cure Wounds|XPHB',p)
rows.append({'case':'EFA Artificer membership helper','helper_result':r.on_list(sp,'Artificer'),'actual_source_membership':[x for x in r.memberships[sp['source']][sp['name']]['class'] if x['name']=='Artificer']})
print(json.dumps(rows,ensure_ascii=False,indent=2))
