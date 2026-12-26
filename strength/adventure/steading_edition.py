"""Unranked source Steading sibling. Existing immutable editions stay unchanged."""
import argparse,json,os,shutil,tempfile
from pathlib import Path
from . import party_battle_edition as party,ritual_edition as ritual,steading_sources as source,steading_characters as characters,steading_choices as choices,custody_events,ammunition
from .live_pilot import ROOT,HERE,encode,sha,tree,refresh_runtime_manifests
from .native_edition import once

FILES=('steading.mjs','steading_turns.mjs','steading_geometry.mjs','steading_policy.mjs','steading_effects.mjs','steading_context.mjs','custody_events.mjs','ammunition.mjs')

def install(dest,packet):
 adv=dest/'adventure'
 for n in FILES:shutil.copyfile(HERE/n,adv/n)
 scenes=dest/Path(packet['dayPath']).with_name('scenes.mjs');old=party.reviewed(scenes,b'function giantSteading(',b'function plague(','3a21cbaa102b004c3ba2f10882c28a3ce2b4ff77a34653899887cbaf4968aadf')
 scenes.write_bytes(once(scenes.read_bytes().replace(b'\r\n',b'\n'),old,b"function giantSteading(){throw Error('Use adventure/steading.mjs for the source local chain');}\n\n"))
 p=dest/packet['combatPath'];b=ritual.port(p.read_bytes())
 b=once(b,b'const initial=foes.reduce((n,e)=>n+e.hp,0);',b'const initial=foes.filter(e=>!e.sceneFriendly).reduce((n,e)=>n+e.hp,0);')
 b=once(b,b'const left=foes.filter(e=>e.hp>(o.until??0));const survivors=',b'const left=foes.filter(e=>!e.sceneFriendly&&!e.sceneDeparted&&e.hp>(o.until??0));const survivors=')
 p.write_bytes(b)
 p=adv/'native-battle.mjs';heal=os.path.relpath(dest/packet['ownTurns']['healing']['path'],adv).replace(os.sep,'/')
 p.write_bytes(p.read_bytes()+f'\nexport {{healAmount}} from {json.dumps(heal)};\n'.encode())
 p=adv/'party_battle.mjs';b=once(p.read_bytes(),b'information={},...extra',b'information={},steading=null,...extra')
 b=once(b,b'  const native=nativeDayClock',b'  const npcRegistry=steading&&steadingRegistry(day,roster,steading);\n  const native=nativeDayClock')
 b=once(b,b'#Actor.pay`,operations});',b'#Actor.pay`,operations,npcRegistry});')
 b=once(b,b'check(Array.isArray(spec.names)',b'check((npcRegistry&&spec.npcOperationId!==undefined)||Array.isArray(spec.names)')
 b=once(b,b'bindScene({party,day,session:()=>session})',b'bindScene({party,day,npcRegistry,session:()=>session})')
 b=once(b,b'actors:party.actors.map((m,i)=>({id:m.id,identity:m.identity,zone:members[i].zone,io:m.io})),',b'actors:[...party.actors.map((m,i)=>({id:m.id,identity:m.identity,zone:members[i].zone,io:m.io})),...npcRegistry.actors],')
 b=once(b,b'[armorAdapter(party),...(scene.adapters??[])]',b'[armorAdapter(party),...npcRegistry.adapters,...(scene.adapters??[])]')
 p.write_bytes(b+b"\nimport {steadingRegistry} from './steading_turns.mjs';\n")
 p=adv/'session.mjs';b=once(p.read_bytes(),b'this.#verification.groups.npc.includes(actorId) &&',b"(this.#verification.groups.npc.includes(actorId) || this.#verification.groups.party[q.boundary.index]===actorId && payment?.timing==='native-own-turn') &&")
 p.write_bytes(once(b,b'  nextEvent() {',b'  nextEventAt(){const t=this.#soon();return t===Infinity?null:t;}\n  nextEvent() {'))
 p=adv/'native_payments.mjs';p.write_bytes(once(p.read_bytes(),b'hp:a.hp,maxHp:a.p.hp,',b'hp:a.hp,maxHp:a.p.hp,prone:!!a.prone,stable:a.stable,successes:a.successes,failures:a.failures,'))
 # Narrow scene-only callbacks, registered against the original live Actor.
 p=dest/packet['nativePath'];b=p.read_bytes();start=b.index(b'  hit(amount,dice,alreadyResisted=false)');end=b.index(b'\n}\nexport function uniformProfile',start)
 hit=b[start:end+1]
 if sha(hit)!='34d2c21acd4ee10fd243285298c9e916ab6d959519727840538f2b9ac0d875be':raise ValueError('changed Actor.hit source seam '+sha(hit))
 rel=os.path.relpath(adv/'steading_context.mjs',p.parent).replace(os.sep,'/')
 b=once(b,b"else if(this.con&&!barbsTest(this,dice,Math.min(30,Math.max(10,Math.floor(amount/2))),this.p.save[2]))this.con='';",b"else if(this.con&&!(steadingConcentration(this,amount,dice)??barbsTest(this,dice,Math.min(30,Math.max(10,Math.floor(amount/2))),this.p.save[2])))this.con='';")
 b=once(b,b'this.hp=Math.max(0,this.hp-amount+taken);',b'this.hp=steadingHpFloor(this,Math.max(0,this.hp-amount+taken),this.dead)??Math.max(0,this.hp-amount+taken);')
 b=once(b,b"this.shortCount++;this.rageOn=false;this.summon=0;this.con='';this.aura=false;",b"this.shortCount++;this.rageOn=false;this.summon=0;this.con=steadingShortConcentration(this)??'';this.aura=false;")
 p.write_bytes(b+f'\nimport {{steadingConcentration,steadingHpFloor,steadingShortConcentration}} from {json.dumps(rel)};\n'.encode())
 # Register only the actual fixed rules required by the independent shared services.
 refs={r['sourceId']:r for r in packet['sources']}
 for mod,file in [(custody_events,'custody-event-rules.json'),(ammunition,'ammunition-rules.json')]:
  rules=mod.evidence();(adv/file).write_bytes(encode(rules))
  for row in rules['rules'].values():
   r=row['ref'];assert r['sourceId'] not in refs or refs[r['sourceId']]==r;refs[r['sourceId']]=r
 packet['sources']=list(refs.values());(dest/'packet.json').write_bytes(encode(packet))

def build(work):
 work=Path(work).resolve();work.mkdir(parents=True,exist_ok=True)
 base=party.build(work,list(choices.PICKS),cantrip_choices=choices.CANTRIPS,invocation_choices={choices.PICKS[2]:choices.invocation_journal()})
 before=tree(base);packet=json.loads((base/'packet.json').read_bytes());data=source.sources();data.update(characters.qualify(packet))
 card=party.reviewed(ROOT/'docs/work-notes/tier-adventure-days/cards.md',b'### 3A',b'### 3B','e8b36b0f2661aca0b7fb07fae55caad11a5ce80edfa5ef83b54a7da439a013ba')
 data.update(cardSha256=sha(card),criteriaRevision='3A-reliable-next-locator-v1',legacyFunctionSha256='3a21cbaa102b004c3ba2f10882c28a3ce2b4ff77a34653899887cbaf4968aadf',picks=list(choices.PICKS),tomeChoices=choices.TOME_CHOICES,base=base.name,producer=sha(Path(__file__).read_bytes()))
 data['models']={}
 for name in ('Hill Giant','Ogre','Commoner','Warhorse','Dire Wolf'):
  m=data['raw']['bestiary-mm:'+name];ac=m['ac'][0]
  data['models'][name]=dict(name=name,source=m['source'],sourceRef=data['refs']['bestiary-mm:'+name]['sourceId'],hp=m['hp']['average'],ac=ac if isinstance(ac,int) else ac['ac'],size=m['size'][0],speed=m['speed']['walk'],strength=m['str'],init=(m['dex']-10)//2,save=[int(m.get('save',{}).get(k,(m[k]-10)//2)) for k in ('str','dex','con','int','wis','cha')],passive=m['passive'],immune=m.get('immune',[]),resist=m.get('resist',[]))
 data['spells']={r['name']:dict(level=r['level'],components=r['components'],range=r['range'],concentration=any(d.get('concentration') for d in r['duration']),sourceRef=data['refs'][k]['sourceId']) for k,r in data['raw'].items() if isinstance(r,dict) and 'level'in r and 'components'in r}
 with tempfile.TemporaryDirectory(dir=work) as tmp:
  dest=Path(tmp)/'edition';shutil.copytree(base,dest);(dest/'manifest.json').unlink();install(dest,packet)
  (dest/'adventure/steading-binding.json').write_bytes(encode(data));refresh_runtime_manifests(dest)
  manifest=encode(tree(dest));out=work/sha(manifest);(dest/'manifest.json').write_bytes(manifest)
  if out.exists():assert tree(out)==tree(dest)
  else:dest.rename(out)
 assert tree(base)==before
 return out

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--work',required=True);print(build(p.parse_args().work))
