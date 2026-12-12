"""Initial T3 source/selection witnesses, not an assertion of complete characters."""
import ast,json
from pathlib import Path
from .live_pilot import ROOT,encode,sha
from .steading_choices import PICKS,CLERIC_CHOICES

CARDS='docs/work-notes/base-class-trial/cards.py'
CARDS_SHA='421083ac7037dcdd1dcb91a777c2de34bde322981226f25a640647c880ee846f'
PINS={
 'divineOrder':('class/class-cleric.json','/classFeature/24','915104c1fc8477177dcb0c0f8fdbcd4d5d07d67fb9c8d9c5d8631becc1e0074e'),
 'blessedStrikes':('class/class-cleric.json','/classFeature/35','2d7856cdf92c76a084d73ab2dc72faf2d55a810fdb2ee92ede92243f25f28a57'),
 'potent':('class/class-cleric.json','/classFeature/37','6869843031fdc1e358b2a92931fac84606d06101e7c6a0b52ae443d91602ae9b'),
 'scholar':('class/class-wizard.json','/classFeature/17','e986d5f30310bcf1e0aa1369b5b11c5470d264c921aade48e0491825bbd38c03'),
 'weaponMastery':('class/class-rogue.json','/classFeature/26','74a01d5da47a764161f129ed351eb455930c84b66381e43059603a8eb3adb7a1'),
 'steadyAim':('class/class-rogue.json','/classFeature/29','333ce603ff07f93b5ca911d297be4f56f7444a3788877f6ad6355ccd8118d047'),
 'uncannyDodge':('class/class-rogue.json','/classFeature/34','b811b7a53cf5d48d4969331a6d20061eed83f0009e6c09dcd3e30a41e7543bc9'),
 'evasion':('class/class-rogue.json','/classFeature/37','dd45c19664699c26523b9ba2f4db5abc70db955fdd71692a11fddc78de584d1a'),
 'reliableTalent':('class/class-rogue.json','/classFeature/38','e91fb3fe3b0b06ba15809c8cc7b3892085868fbb7c715fcd49abf45263cf8b1d'),
}

def read(path,ptr,expected):
 raw=(ROOT/'5etools-src/data'/path).read_bytes();obj=json.loads(raw)
 for key in ptr.split('/')[1:]:obj=obj[int(key)] if isinstance(obj,list) else obj[key]
 if sha(encode(obj))!=expected:raise ValueError('unreviewed Steading character source '+path+'#'+ptr)
 return dict(row=obj,ref=dict(path='5etools-src/data/'+path,pointer=ptr,sha256=sha(raw),objectSha256=expected,sourceId='XPHB:5etools-src/data/'+path+'#'+ptr,visibility='public',name=obj['name']))

def qualify(packet):
 raw=(ROOT/CARDS).read_bytes()
 if sha(raw)!=CARDS_SHA:raise ValueError('changed actual standard ability/skill producer')
 tree=ast.parse(raw.decode());stats=ast.literal_eval(next(n.value for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='STATS' for t in n.targets)))
 if 'STATS[_c]=((8,14,14,10,12,17)' not in raw.decode():raise ValueError('changed Warlock ability producer')
 stats['Warlock']=((8,14,14,10,12,17),{4:(5,2),8:(5,5),12:(2,2),16:(2,2),19:(2,)})
 rules={k:read(*p) for k,p in PINS.items()};out={}
 for pick in PICKS:
  s=packet['selections'][pick];p=s['profile'];cls=s['identity'];initial,advances=stats[cls];scores=list(initial)
  for level,indices in advances.items():
   if level<=11:
    for i in indices:scores[i]+=1
  if s['level']!=11 or p['stat']!=[(n-10)//2 for n in scores] or p.get('gear') or s['stock'] or s['paid'] or p.get('short') or p.get('named'):
   raise ValueError('unbound initial Steading source branch '+pick)
  q=dict(profileRef=s['sourceId'],profileSha256=sha(encode(p)),level=11,cls=cls,abilityScores=scores,strength=scores[0],
   producerWitness=dict(path=CARDS,sha256=CARDS_SHA),classRefs=s['classFeatures'],classCantrips=s['access'].get('classCantrips'),
   armor=None if cls=='Wizard' else 'Breastplate' if cls=='Cleric' else 'Studded Leather Armor',shield=cls=='Cleric',
   characterComplete=False,scope='Same source base-class projection plus explicit initial cantrips/invocations/choice records. Unreconstructed origin/subclass/feat and other effects are not assumed absent.')
  if cls=='Warlock':
   inv=s.get('tome',{}).get('invocations',{});e=inv.get('record',{}).get('sourceChoiceEvidence')
   if inv.get('unresolvedPositions')!=0 or len(inv.get('known',[]))!=7 or not e or e['phase']!='new-initial-build-before-briefing':raise ValueError('complete explicit initial invocation evidence required')
   q['invocations']=inv;q['invocationRules']={x['name']:read(x['sourceRef']['path'].removeprefix('5etools-src/data/'),x['sourceRef']['pointer'],next(c['objectSha256'] for c in e['catalogue'] if c['uid']==x['name']+'|XPHB')) for x in inv['known']}
  if cls=='Cleric':
   if CLERIC_CHOICES!={'divineOrder':'Protector','blessedStrikes':'Potent Spellcasting'}:raise ValueError('unreviewed explicit Cleric choice')
   q['newInitialChoices']=dict(phase='initial-build-before-briefing',choices=CLERIC_CHOICES,sourceRefs=[rules['divineOrder']['ref'],rules['blessedStrikes']['ref'],rules['potent']['ref']],
       declaration='Explicit new ordinary class choices; not recovered from the legacy WIS damage formula')
  if cls=='Wizard':q['scholar']=dict(skill='Investigation',sourceRef=rules['scholar']['ref'],producerWitness=CARDS_SHA)
  if cls=='Rogue':q['newInitialWeaponMasteries']=dict(weapons=['Rapier|XPHB','Shortbow|XPHB'],sourceRef=rules['weaponMastery']['ref'],phase='initial-build-before-briefing',notRecoveredHistory=True)
  q['choiceRecordId']='source-steading-initial-choices-v1:'+sha(encode(q));out[pick]=q
 return dict(qualified=out,characterRules=rules)
