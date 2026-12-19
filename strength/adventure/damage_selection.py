"""Source-pinned observation/choice/execution seam for the default damage selector."""
from pathlib import Path
import ast
import os
import re
import shutil

from .live_pilot import ROOT, HERE, encode, sha, write
from .native_edition import once
from . import party_edition, damage_power_word

EDITION = 'observed-damage-selection-v1'
EVIDENCE = 'adventure/damage-selection.json'
FORMULA_SOURCE = 'docs/work-notes/tier-adventure-days/trial/combat.mjs'
RAY_SHA256 = '4bb5f1d46060324a3733a09f101cfec73c6a5008388396d3adcd0ebc7bc8f02d'
READY_SHA256 = 'd227ae915d8bfef8889febabf4149474041daf7d62b4f5667ee716a429f53dcf'
SPANS = {
    'offense': (b'export function offense(', b'export function control(',
                '9a3a1324099b53f00c09b80d5efbca0841086960cf5f96b3d63eb41a0a8cef79'),
    'chooseSpell': (b'function chooseSpell(', b'export function readyCombat(',
                    '0d376bf1b65f7bf40f9d121e3d572c29c95051c15e85213f8bb2924b51d337e6'),
    'spellHit': (b'function spellHit(', b'function attackCantrip(',
                 'd5d9fa60167310f60dab0a3154e67df5620c7af7e7b758749db58270c511a22d'),
}


def span(source, start, end):
    if source.count(start) != 1 or source.count(end) != 1:
        raise ValueError('unreviewed damage-selection function boundaries')
    return source[source.index(start):source.index(end)]


def formulas():
    source = (ROOT/FORMULA_SOURCE).read_bytes().replace(b'\r\n', b'\n')
    raw = span(source, b'const ray = ', b'\nconst statIndex=')
    ready = span(source, b'export function readyCombat(', b'function spellHit(')
    if sha(raw) != RAY_SHA256 or sha(ready) != READY_SHA256:
        raise ValueError('unreviewed complete native damage formulas')
    def literal(text):
        return ast.literal_eval(re.sub(r'\b(false|true)\b', lambda m: m[0].title(), text))
    values = literal(raw.decode()[len('const ray = '):].strip().removesuffix(';'))
    prefix = b"p.offense.push(['Psychic Scream',"
    if ready.count(prefix) != 1:
        raise ValueError('unreviewed Psychic Scream formula override')
    begin = ready.index(prefix)+len(b'p.offense.push(')
    name, rule = literal(ready[begin:ready.index(b');', begin)].decode())
    values[name] = rule
    return values, dict(path=FORMULA_SOURCE, rayLfSha256=RAY_SHA256, readyCombatLfSha256=READY_SHA256,
                        meaning='Formula availability only; acquisition, preparation and current payment are exclusively source IO decisions')


def catalog(packet):
    spells = {}
    for entry in packet['index']['spells']:
        ref = entry['ref']
        row = party_edition.read_ref(ref)
        distance = row.get('range', {}).get('distance', {})
        kind, amount = distance.get('type'), distance.get('amount')
        feet = (amount if kind == 'feet' else amount * 5280 if kind == 'miles' else None) if isinstance(amount, (int, float)) else None
        if kind == 'touch':
            feet = 5
        # A self-origin without a printed area extent is not a zero-range
        # attack. It needs its actual effect/weapon geometry, not an imputation.
        spells[ref['sourceId']] = dict(ref=ref, rangeFt=feet, printedRange=row.get('range'), time=row.get('time'), dealsDamage=bool(row.get('damageInflict')),
                                   rowSha256=sha(encode(row)))
    rows, proof = formulas()
    power_word = damage_power_word.rules(packet)
    if 'Power Word Kill' in rows:
        raise ValueError('Power Word Kill unexpectedly entered legacy generic damage formulas')
    rows['Power Word Kill'] = power_word['nativeFormula']
    return dict(edition=EDITION, spells=spells, formulas=rows, formulaSource=proof, powerWordKill=power_word,
                note='Printed ranges qualify candidates; original typed native damage formulas and actual effects remain bounded legacy implementations.')


def combat(source, bridge):
    functions = {}
    for name, (start, end, expected) in SPANS.items():
        body = span(source, start, end)
        if sha(body) != expected:
            raise ValueError('unreviewed damage-selection function: '+name)
        functions[name] = dict(originalLfSha256=expected)
    b = once(source, b'function chooseSpell(a,foes,near,desperate,reach){',
             b'''function chooseSpell(a,foes,near,desperate,reach){
  const observed=chooseObservedDamage(a,foes,near,desperate,reach);
  if(observed!==undefined)return observed; // undefined means explicitly unmigrated scene, never missing observed data''')
    b = once(b, b'  const a=day.party[i],p=a.p,d=day.rd[i], [n,s,pay]=choice;',
             b'''  const a=day.party[i],p=a.p,d=day.rd[i], [n,s,pay]=choice;
  const observed=executeObservedDamage(a,choice,foes);
  if(observed){if(!observed.paid)return;foes=observed.targets;}
  if(observed&&n==='Power Word Kill'){
    const result=resolveObservedPowerWordKill(a,choice,{roll:()=>Array.from({length:12},()=>d.die(12)),
      damage:(target,amount)=>reduceHP(target,amount,'psychic','self',{owner:i})});
    day.assigned(i,'combat');return result.status==='coverage-gap'?'damage-effect-gap':undefined;
  }''')
    b = once(b, b'  a.pay(n,pay);const [min,k,die,up,flat,stat,ty,half,count]=s;',
             b'  if(!observed)a.pay(n,pay);const [min,k,die,up,flat,stat,ty,half,count]=s;')
    b = once(b, b"  if(e.m.type!=='object'&&e.sight!==false&&e.hp>=45&&foes.length===1&&opt.urgent&&e.m.name!=='Vecna the Archlich'",
             b"  if(!observedDamageEnabled(a)&&e.m.type!=='object'&&e.sight!==false&&e.hp>=45&&foes.length===1&&opt.urgent&&e.m.name!=='Vecna the Archlich'")
    b = once(b, b'    spellHit(day,i,spell,foes);', b"    if(spellHit(day,i,spell,foes)==='damage-effect-gap')return;")
    for name, (start, end, _) in SPANS.items():
        functions[name]['derivedLfSha256'] = sha(span(b, start, end))
    b += f'\nimport {{chooseObservedDamage,executeObservedDamage,observedDamageEnabled,resolveObservedPowerWordKill}} from "{bridge}";\n'.encode()
    return b, dict(edition=EDITION, producerSha256=sha(Path(__file__).read_bytes()), functions=functions,
                  inputStage='After inherited source-effect/reaction/turn overlays; original parent modules remain pinned by party/horizon proofs',
                  preserved='Original Actor/source IO, foe identities, effects, RNG, explicit urgent, actual rounds, deadlines and horizon overlay',
                  remaining=['Other offense alternatives/control/physical paths remain truth-aware or separately bounded',
                             'No complete effect or strategy census; no score/ranking eligibility'])


def session(source):
    start, end = b'  #runNative() {', b'\n  #turnAuthority = null;'
    old = span(source, start, end)
    expected = '1d9eeb5aa10c11d5b78d3d98eed74f2b950081c2300c4f3b1161b389c6e1155a'
    if sha(old) != expected:
        raise ValueError('unreviewed paid damage gap Session seam')
    b = once(source, b'      if(q.done)this.#closeNative(\'finished\');', b'''      const effectGap=q.damageDecisions?.find(d=>d.kind==='power-word-kill-effect'&&d.status==='coverage-gap');
      if(effectGap){this.#nativeFault(Error(effectGap.reason));this.#closeNative('unscorable');return;}
      if(q.done)this.#closeNative('finished');''')
    return b, dict(originalLfSha256=expected, derivedLfSha256=sha(span(b,start,end)),
                   meaning='Record actual native payment/effect before reporting a paid execution gap; stop the unresolved encounter without fabricating a result')


def party(source):
    b = once(source, b'  const native=nativeDayClock', b'''  const damage=bindDamageSelection({party,day,ioCall:(a,fn)=>{
    const binding=bindings.get(a);check(binding&&!binding.inside,'nested damage source IO');
    binding.inside=true;try{return fn(binding.member.io);}finally{binding.inside=false;}
  }});
  const native=nativeDayClock''')
    b = once(b, b'members:roster,ownTurns,edition:', b'members:roster,ownTurns,damage,edition:')
    b = once(b, b'  session=new AdventureSession({...scene', b'''  damage.configure(scene.damagePolicy);
  const originalGeometry=scene.geometry;
  scene={...scene,geometry:{...originalGeometry,sense:req=>({...originalGeometry.sense(req),damageSelection:damage.view(req.actorId)})}};
  session=new AdventureSession({...scene''')
    b = once(b, b'{party,day,session,nativeClock,enrollment,', b'{party,day,session,nativeClock,enrollment,damageSelection:Object.freeze({view:damage.view,preview:damage.preview,audit:damage.audit}),')
    b = once(b, b'complete:false,rankEligible:false,limits,featureGaps,', b'complete:false,rankEligible:false,limits:[...limits,...damage.bounds()],featureGaps,')
    return b + b"\nimport {bindDamageSelection} from './damage_observation.mjs';\n"


def clock(source):
    b = once(source, b'ownTurns=null', b'ownTurns=null,damage=null')
    b = once(b, b'      const o=options(input,ids);', b'      damage?.checkArena(arena);\n      const o=options(input,ids);')
    b = once(b, b'          const boundary=edge,payments=[];', b'          const boundary=edge,payments=[],damageStart=damage?.count()??0;')
    b = once(b, b'try{q=observeDuring(roster,payments,()=>it.next());}finally{hitFrame=null;}',
             b'''try{const run=()=>observeDuring(roster,payments,()=>it.next());
            q=damage?damage.dispatch({arena,zone,now,positions,boundary},run):run();
          }finally{hitFrame=null;}''')
    return once(b, b'return {boundary,done:q.done,result,payments,timingRef:',
                b'return {boundary,done:q.done,result,payments,damageDecisions:damage?.since(damageStart)??[],timingRef:')


def assets(dest, adv, packet):
    for name in ('damage_policy.mjs', 'damage_observation.mjs', 'damage_power_word.mjs'):
        shutil.copyfile(HERE/name, adv/name)
    write(adv/'damage-spells.json', encode(catalog(packet)))


def bridge(combat_path, adv):
    return os.path.relpath(adv/'damage_observation.mjs', combat_path.parent).replace(os.sep, '/')
