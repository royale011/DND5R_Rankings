"""A separate EFA6 RMI workshop with the source Actor and actual turn clock."""
from pathlib import Path
import json
import os
import shutil
import tempfile
from . import party_edition, turn_rules
from .live_pilot import HERE, ROOT, write, encode, sha, tree, refresh_runtime_manifests
from .native_edition import once

PICKS=['Artificer:6:0:0:0:0','Fighter:6:0:0:0:0','Barbarian:6:0:0:0:0','Rogue:6:0:0:0:0']

def mechanism_session():
    raw=(HERE/'session.mjs').read_bytes()
    b=turn_rules.session(raw)
    b=once(b,b'  #now = 0;',b'  #mechanismEvents = null;\n  #now = 0;')
    b=once(b,b'finishRest = null})',b'finishRest = null, mechanismEvents = null})')
    b=once(b,b'    this.#turnAuthority = turnAuthority;',b'''    requireThat(mechanismEvents===null||typeof mechanismEvents==='function','invalid mechanism event drain');
    this.#mechanismEvents=mechanismEvents;
    this.#turnAuthority = turnAuthority;''')
    b=once(b,b'try { return fn(); } finally { this.#busy = false; }',
           b'try { this.#flushMechanisms(); return fn(); } finally { this.#busy = false; }')
    start=b'''  schedule(event) {
    return this.#write(() => {
      const w = data(event);'''
    b=once(b,start,b'''  #flushMechanisms(){
    const events=this.#mechanismEvents?.()??[];
    requireThat(Array.isArray(events),'invalid mechanism events');
    for(const event of events)this.#enqueueMechanism(event);
  }
  schedule(event) { return this.#write(() => this.#enqueueMechanism(event)); }
  #enqueueMechanism(event) {
      const w = data(event);''')
    b=once(b,b'''      return id;
    });
  }
  #runWorld(w)''',b'''      return id;
  }
  #runWorld(w)''')
    b=once(b,b'''  nextEvent() {
    const t = this.#soon();''',b'''  nextEvent() {
    this.#write(()=>{}); // enroll a real death's pending expiry before advancing
    const t = this.#soon();''')
    b=once(b,b'        this.#runOwnTurns(t);',b'        this.#runOwnTurns(t);\n        this.#flushMechanisms();')
    return b,dict(sourceSha256=sha(raw),installedSha256=sha(b),scope='source RMI deferred world events only; no query flush or extra turns')

def build(work, choices):
    work=Path(work).resolve();party_edition.require(not work.is_relative_to(ROOT),'external RMI work required')
    base=party_edition.build(work,PICKS,rmi_choices={PICKS[0]:choices},
        cantrip_choices={PICKS[0]:['Guidance|XPHB','Fire Bolt|XPHB']})
    original=tree(base)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        dest=Path(tmp)/'edition';shutil.copytree(base,dest);(dest/'manifest.json').unlink();adv=dest/'adventure'
        packet=json.loads((dest/'packet.json').read_bytes())
        body=(dest/packet['nativePath']).read_bytes();start=body.index(b'  hit(amount,dice,alreadyResisted=false) {');end=body.index(b'\n  }\n}',start)+5
        hit=body[start:end]
        party_edition.require(sha(hit)=='34d2c21acd4ee10fd243285298c9e916ab6d959519727840538f2b9ac0d875be','review changed original Actor.hit')
        refs=turn_rules.evidence(dest,packet['nativePath'])
        rel=lambda p:os.path.relpath(dest/p,adv).replace(os.sep,'/')
        write(adv/'rmi-own-turns.mjs',turn_rules.binding(rel(packet['nativePath']),rel(refs['healing']['path']),refs))
        shutil.copyfile(HERE/'turn_authority.mjs',adv/'turn_authority.mjs')
        session,evidence=mechanism_session();evidence['nativeHit']={'path':packet['nativePath'],'symbol':'Actor.hit','methodSha256':sha(hit)};write(adv/'rmi-session.mjs',session)
        shutil.copyfile(HERE/'rmi_scene.mjs',adv/'rmi_scene.mjs')
        write(adv/'rmi-host-evidence.json',encode(evidence))
        refresh_runtime_manifests(dest);manifest=encode(tree(dest));out=work/sha(manifest);write(dest/'manifest.json',manifest)
        if out.exists():party_edition.require(tree(out)==tree(dest),'changed RMI edition')
        else:dest.rename(out)
        party_edition.require(tree(base)==original,'changed parent party edition')
        return out
