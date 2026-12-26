"""Cold: python -m strength.adventure.icecrown_finish_edition --work /tmp/4a"""
import argparse
import shutil
import tempfile
from pathlib import Path

from . import icecrown_edition as parent
from .icecrown_finish_rules import sources
from .live_pilot import HERE, encode, sha, tree, refresh_runtime_manifests
from .native_edition import once


def patch(path, digest, *pairs):
    text = path.read_bytes()
    if sha(text) != digest:
        raise ValueError('unreviewed F2 seam: '+path.name)
    for old, new in pairs:
        text = once(text, old.encode(), new.encode())
    path.write_bytes(text)


def extend(adv):
    # Opt-in calls only in the COPY; original releases and shared code are untouched.
    patch(adv/'icecrown.mjs', '310eb0745419721f9bb87179a0d28be209168d682ad72e96df447083d8756455',
          ('{seed=1,...f2}', '{seed=1,continuation=null,...f2}'),
          ("holder:id,sourceRef:ref})),clock:", "holder:id,sourceRef:ref})).concat(continuation?.stock??[]),clock:"),
          ('pick,zone:real,lastLongRest', 'pick,zone:continuation?.entry??real,lastLongRest'),
          ('seed,f2,scene:{zones:[real,dream].map(id=>({id,sourceRef:ref})),verification:{sourceRef:ref,groups:{guards:L,patient:[D]}},',
           'seed,f2:{...f2,continuation},scene:{zones:[real,dream,...(continuation?.zones??[])].map(id=>({id,sourceRef:ref})),\n'
           '    ...continuation?.scene,verification:{sourceRef:ref,groups:{guards:L,patient:[D],...continuation?.groups}},'),
          ("briefing:'Conditioned F2 entry; Svalna did not enter. No F1 clearance, rest or item award.',",
           "briefing:continuation?.briefing??'Conditioned F2 entry; Svalna did not enter. No F1 clearance, rest or item award.',"),
          ("  if(!h.session.startNative({zone:real,", "  continuation?.bind(h,stock);\n  if(!h.session.startNative({zone:continuation?.entry??real,"))
    patch(adv/'icecrown_geometry.mjs', 'a8cb1d323f674d88dcb38cca03e9e93f919b6bc3797920a4d9e9b2c660e4e0eb',
          ('export function board(){', 'export function board(extra=null){'),
          ('  const pos=', '''  const retired=new Set();
  for(const [id,p] of Object.entries(extra?.seats??{}))at.set(id,p);
  const pos='''),
          ('[...ids,D,...L].filter', '(extra?[D,...at.keys()]:[...ids,D,...L]).filter'),
          ('const free=(p,z,id)=>supported(p,z)&&dist(p,body[z])>0&&[...at].every(([other,q])=>id===other||q.zone!==z||dist(p,q)>0);',
           '''const free=(p,z,id)=>(extra?.supports?.(p,z)??supported(p,z))&&(!body[z]||dist(p,body[z])>0)&&
      [...at].every(([other,q])=>id===other||retired.has(other)||q.zone!==z||dist(p,q)>0);'''),
          ('q=rect(x,y);', 'q=rect(x,y,p.w);'),
          ('const n=rect(p.x+dx,p.y+dy)', 'const n=rect(p.x+dx,p.y+dy,p.w)'),
          ('  return {zone,pos,distance,targets,move,through,', '''  const walkAcross=(id,to)=>{
    const p=at.get(id),q=rect(p.x,1,p.w);
    if(p.zone!==extra?.entry||p.y!==0||to!==real||!free(q,to,id))return false;
    at.set(id,{...q,zone:to});return true;
  };
  return {zone,pos,distance,targets,move,through,walkAcross,next,dist,retire:id=>retired.add(id),'''))
    patch(adv/'icecrown_npcs.mjs', '7669358cf5c431fe567ccbcad380e99341e21904c11a14a9ff2c95e2afb13ea1',
          ("const {plan='mass'", "const {continuation=null,plan='mass'"),
          ('const space=board()', 'const space=board(continuation?.geometry)'),
          ('  const unit=id=>', '''  const extra=continuation?.install({day,space,monsters,members,dragon,unit:id=>unit(id),able:id=>able(id),
    visible:(...args)=>visible(...args),log,ticket,pay,stopped,npcMayCast,hurtDragon,castHeal,castPcHeal,
    frame:event=>frame.push(event),opts:{counters,resist,lichLR}});
  const unit=id=>'''),
          ('stack.add(id);const interrupted=stopped(id,stack);',
           'extra?.seeReaction(id);stack.add(id);const interrupted=stopped(id,stack);'),
          ("sourceRef:binding.refs[isDragon?'dragon':'lich'].ref", "sourceRef:binding.refs[isDragon?'dragon':id==='Svalna'?'svalna':L.includes(id)?'lich':'abomination'].ref"),
          ('const actors=[D,...L].map(id=>({id,role:\'npc\',zone:real,',
           "const actors=[D,...L,...(extra?.foeIds??[])].map(id=>({id,role:'npc',zone:positions(id),"),
          ('*6/7);', '*6/order.length);'),
          ("spec.zone===real&&spec.npcOperationId", "spec.zone===(started?real:continuation?.entry??real)&&spec.npcOperationId"),
          ('start===party.clock()&&placements.every(p=>p.at===real)',
           'start===party.clock()&&placements.every(p=>p.at===(extra ? positions(p.id) : real))'),
          ('...L.map(id=>({id,total:shared}))].sort', '...L.map(id=>({id,total:shared})),...(extra?.initiative()??[])].sort'),
          ('for(const id of [...ids,D,...L])', 'for(const id of [...ids,D,...L,...(extra?.foeIds??[])])'),
          ('function pcTurn(id,now){', '''function castPcHeal(id,target){
    const q=ticket(id,'Healing Word');if(!q||!unit(target)||unit(target).dead||!visible(id,target,60))return false;
    if(stopped(id)){unit(id).bonus=false;log('cast-interrupted',{id,spell:'Healing Word'});return true;}
    pay(id,q);const a=unit(id),n=2*q.t.cost.rank;
    const healed=singleSpellHealing(a,unit(target),['slot',q.t.cost.rank],day.rd[a.sccIndex].sum(n,4)+a.p.prime);
    log('pc-heal',{id,target,spell:'Healing Word',healed});return true;
  }
  function pcTurn(id,now){'''),
          ('    let main=true,choice', '    const before=space.copy(id);\n    let main=true,choice'),
          ("    if(choice==='approach-door'){", "    if(extra)({choice,left}=extra.beforePC(id,{choice,left,spendMain}));\n    if(choice==='approach-door'){"),
          ("if(id==='Rogue'&&able(id)", "if(!extra&&id==='Rogue'&&able(id)"),
          ("    if(choice&&choice!=='approach-door')castHeal(id,choice,choice==='Cure Wounds'?6:undefined,spendMain);",
           "    if(extra)extra.pc(id,{choice,spendMain,walk,main:()=>main,moved:()=>before.x!==space.copy(id).x||before.y!==space.copy(id).y||before.zone!==positions(id)});\n"
           "    else if(choice&&choice!=='approach-door')castHeal(id,choice,choice==='Cure Wounds'?6:undefined,spendMain);"),
          ('    if(healed)dragon.sccNear', "    if(extra&&spell==='Mass Heal')extra.massHeal(id,700-healed,singleSpellHealing);\n    if(healed)dragon.sccNear"),
          ("    e.hp=Math.max(0,e.hp-damage);log('Rend'",
           "    if(extra)extra.hurtEnemy(e,damage,'piercing',D,'Rend');else e.hp=Math.max(0,e.hp-damage);log('Rend'"),
          ("    if(round===1&&dragon.bonds==='bound')", "    if((extra ? extra.firstDragonTurn() : round===1)&&dragon.bonds==='bound')"),
          ("        if(members.has(owner))pcTurn(owner,now);else if(able(owner)){if(owner===D)dragonTurn();else lichTurn(unit(owner));}\n        if(hasTurn)legendaryWindow();",
           '''        if(members.has(owner))pcTurn(owner,now);
        else if(able(owner)){
          if(owner===D){if(!extra||extra.activeF2()){dragonTurn();extra?.gift();}}
          else if(extra)extra.hostile(unit(owner));else lichTurn(unit(owner));
        }
        if(hasTurn){legendaryWindow();extra?.legendary(owner);}'''),
          ('round=1+Math.floor(step/7);owner=order[step%7].id;', 'const n=order.length;round=1+Math.floor(step/n);owner=order[step%n].id;'),
          ('cleared=step%7===0&&monsters.every(e=>e.hp===0);', 'cleared=step%n===0&&(extra ? extra.terminal() : monsters.every(e=>e.hp===0));'),
          ('step===limit*7;', 'step===limit*n;'),
          ('(limit+extraRounds)*7', '(limit+extraRounds)*order.length'),
          ('atTurn(1+Math.floor(step/7),order[step%7].id);', 'atTurn(1+Math.floor(step/n),order[step%n].id);'),
          ("status:'unfinished',rankEligible:false", "status:extra?.status()??'unfinished',rankEligible:false"),
          ('Math.floor(step/7)+1', 'Math.floor(step/order.length)+1'),
          ('actors,adapter,visible,space,dragon,monsters,journal,pending,atTurn};', 'actors,adapter,visible,space,dragon,monsters,journal,pending,atTurn,extra};'))


def build(work):
    work = Path(work).resolve()
    base = parent.build(work)
    frozen = tree(base)
    binding = sources()
    binding.update(parent=base.name, producer=sha(Path(__file__).read_bytes()))
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        dest = Path(tmp)/'edition'
        shutil.copytree(base, dest)
        (dest/'manifest.json').unlink()
        adv = dest/'adventure'
        for name in ('icecrown_finish', 'icecrown_finish_policy'):
            shutil.copyfile(HERE/(name+'.mjs'), adv/(name+'.mjs'))
        (adv/'icecrown-finish-binding.json').write_bytes(encode(binding))
        extend(adv)
        refresh_runtime_manifests(dest)
        manifest = encode(tree(dest))
        out = work/sha(manifest)
        (dest/'manifest.json').write_bytes(manifest)
        if tree(base) != frozen:
            raise RuntimeError('changed F2 parent')
        if not out.exists():
            dest.rename(out)
        elif tree(out) != tree(dest):
            raise RuntimeError('changed 4A child')
    return out


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work', required=True)
    print(build(p.parse_args().work))
