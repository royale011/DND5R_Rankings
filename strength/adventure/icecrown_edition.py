"""Cold: python -m strength.adventure.icecrown_edition --work /tmp/f2"""
import argparse
import json
import shutil
import tempfile
from pathlib import Path
from . import party_battle_edition as party
from .icecrown_rules import sources
from .live_pilot import HERE, ROOT, encode, sha, tree, refresh_runtime_manifests
from .native_edition import once

PICKS = [k+':19:0:0:0:0' for k in ('Wizard','Cleric','Warlock','Rogue')]


def scoped(path, symbol, digest, replacements, imports=b'', *, method=False):
    b = path.read_bytes()
    start = b.index((b'  ' if method else b'export function ')+symbol+b'(')
    end = b'\n  }\n' if method else b'\n}\n'
    fn = b[start:b.index(end,start)+len(end)-1]
    if sha(fn) != digest: raise ValueError('unreviewed '+symbol.decode())
    new = fn
    for old, replacement in replacements: new = once(new, old, replacement)
    path.write_bytes(once(b,fn,new)+imports)


def build(work):
    work = Path(work).resolve()
    rules = sources()
    base = party.build(work,PICKS)
    frozen = tree(base)
    packet = json.loads((base/'packet.json').read_bytes())
    trial = Path(packet['combatPath']).parent
    for k,h in rules['legacy']['functions'].items():
        for source,key in [(ROOT/rules['legacy']['rawFile'],'raw'),(base/trial/'high.mjs','materialized')]:
            text=source.read_text().split('function '+k+'(',1)[1].split('\n}\n',1)[0]
            if sha(('function '+k+'('+text+'\n}').encode())!=h[key]: raise ValueError('changed '+k+'/'+key)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        dest = Path(tmp)/'edition'
        shutil.copytree(base,dest); (dest/'manifest.json').unlink()
        adv = dest/'adventure'
        for f in ('icecrown','icecrown_geometry','icecrown_npcs','icecrown_policy'):
            shutil.copyfile(HERE/(f+'.mjs'),adv/(f+'.mjs'))
        rules.update(picks=PICKS,base=base.name,producer=sha(Path(__file__).read_bytes()))
        (adv/'icecrown-binding.json').write_bytes(encode(rules))
        (adv/'f2-original.mjs').write_text('\n'.join('export {'+names+'} from "../'+(trial/f).as_posix()+'";' for names,f in [
            ('healAmount,singleSpellHealing,damagingCast,blessHealed,damageAfterBarrier,endTurn','healing.mjs'),
            ('barbsTest,barbsFace,simpleEnemySave,usedLegendary','barbs.mjs'),('ownFace','../../published-coverage/barbs_named_runtime.mjs'),('dexHalf','routes.mjs')]))
        scoped(adv/'party_battle.mjs',b'openPartyBattle','5d9a1684e57ba0856e1c2dfecb151b203d4ab1fea6cccbab3cee91cce68281f4',[
            (b'bindScene=null,',b'f2=null,bindScene=null,'),
            (b'  const native=nativeDayClock',b'''  const frost=f2===null?null:f2Registry({day,party,roster,ownTurns,f2,certifyParty,ioCall:(a,fn)=>{
    const b=bindings.get(a);check(b&&!b.inside,'nested F2 IO');b.inside=true;try{return fn(b.member.io);}finally{b.inside=false;}
  }});
  const native=nativeDayClock'''),
            (b'`,operations});',b'`,operations,npcRegistry:frost});'),
            (b'    check(Array.isArray(spec.names)',b'    if(frost)return frost.open(spec,...args);\n    check(Array.isArray(spec.names)'),
            (b'actors:party.actors.map((m,i)=>({id:m.id,identity:m.identity,zone:members[i].zone,io:m.io})),',b'actors:[...party.actors.map((m,i)=>({id:m.id,identity:m.identity,zone:members[i].zone,io:m.io})),...(frost?.actors??[])],'),
            (b'adapters:[armorAdapter(party),',b'adapters:[armorAdapter(party),...(frost?[frost.adapter]:[]),'),
            (b'  // Rest periods',b'  frost?.attach(session);\n  // Rest periods'),
            (b'{party,day,session,nativeClock,enrollment,',b'{party,day,session,nativeClock,enrollment,frost,')],b"\nimport {f2Registry} from './icecrown_npcs.mjs';\n")
        scoped(adv/'native_payments.mjs',b'nativePayments','5cf83679e7347eeb0a2e0de4bbe1b1aebd61ad23dbaa08e19e9760bfb0d4a4da',[
            (b'const unable=()=>a.dead',b'const unable=()=>a.unconscious||a.special?.unconscious||a.dead'),
            (b'dead:a.dead,incapacitated:',b'dead:a.dead,stable:a.stable,failures:a.failures,successes:a.successes,incapacitated:'),
            (b'      if(inventory.allows',b'''      const c=cast.components, inv=snap.state.inventory;
      if(c.verbal && (inv.canSpeak!==true || a.silenced || a.special?.silenced))continue;
      if(c.somatic && !c.materials.length && inv.freeHand!==true)continue;
      // Only the enrolled physical service resolves actual matching material / held
      // class focus with the somatic hand. A plain adapter can prove an accessible
      // ordinary pouch, not an unspecified focus or a costly/consumable bundle.
      if(c.materials.length && !hasCastingInventory(inventory) && !(inv.componentPouch===true && inv.freeHand===true &&
          c.materials.every(m=>m.focusOrPouchAllowed&&!m.minCp&&!m.consumed))){gap('unbound current material hand or custody',g);continue;}
      if(inventory.allows'''),
            (b"      if(!unit){",b"      const triggered=base.unit==='reaction'&&spell==='Counterspell'&&route==='slot'&&a.react&&f2Trigger(a);\n      if(!unit&&!triggered){"),
            (b'const duration=base.number*unit+extraSeconds;',b'const duration=triggered?0:base.number*unit+extraSeconds;'),
            (b'const channel=cast.timing',b"const channel=triggered?'reaction':cast.timing")],b"\nimport {f2Trigger} from './icecrown_npcs.mjs';\nimport {hasCastingInventory} from './casting_inventory.mjs';\n")
        # Only patch these verified methods in the new addressed runtime. Post-
        # resistance damage is taken even when temp HP absorbs all HP loss.
        actors = dest/packet['nativePath']
        scoped(actors,b'hit','5c7b8e35f2fb41d4577d5a84959b3db5fea3208b3b540516880307dc7a4473d3',[
            (b'alreadyResisted=false)',b'alreadyResisted=false,critical=false)'),
            (b'if(!amount||this.hp<=0)return;',b'if(!(amount>0)||this.dead)return;'),
            (b'    if(amount-taken>=',b'''    if(this.hp===0){
      this.stable=false;
      this.failures+=critical?2:1;
      if(this.failures>=3||amount>=this.p.hp)this.dead=true;
    }
    if(amount-taken>=''')],method=True)
        scoped(actors,b'deathSave','17772c9a8390c050ad899057dbfc24d5ef4e38544df6a649e8df951e3537730c',[
            (b'this.stable=this.successes>=3;',b'this.stable=this.successes>=3;\n    if(this.stable)this.successes=this.failures=0;')],method=True)
        refresh_runtime_manifests(dest)
        manifest=encode(tree(dest)); out=work/sha(manifest); (dest/'manifest.json').write_bytes(manifest)
        if tree(base)!=frozen: raise RuntimeError('changed parent')
        if not out.exists(): dest.rename(out)
        elif tree(out)!=tree(dest): raise RuntimeError('changed F2 edition')
    return out


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--work',required=True);print(build(p.parse_args().work))
