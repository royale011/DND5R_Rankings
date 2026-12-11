"""Evidence and Session glue for 3B turn points. No changes to IO prices or shared hosts."""
from . import plague_rules, turn_rules
from .live_pilot import ROOT, encode, sha
from .module_loot_review import Sources, at
from .native_edition import once
from .party_edition import require, source_ref

SPELLS = ('Greater Restoration', 'Lesser Restoration', 'Heal', 'Healing Word', 'Cure Wounds',
          'Goodberry', 'Create Food and Water', 'Mage Armor', 'Purify Food and Drink')


def evidence(rules):
    src = Sources(ROOT, plague_rules.SOURCE)

    def row(path, ptr, pin):
        obj = at(src.read(path), ptr)
        require(sha(encode(obj)) == pin, 'changed action timing source: ' + ptr)
        return dict(ref=source_ref(path, ptr, {**obj, 'source': 'XPHB'}), objectSha256=pin)

    refs = {k: row(turn_rules.BOOK, ptr, pin) for k, (ptr, pin) in {
        **turn_rules.RULES,
        'splitMove': ('/bookData/0/data/1/entries/16/entries/3/entries/6',
                      '45db8a853988e1e46c9bb50b8e5bfac6c12f899092b6d9685bb3eb7f97bcd14b'),
        'castingTime': ('/bookData/0/data/7/entries/3/entries/4',
                        '901738f512cab5ef19a09bab7cfd21a804de6769f32a39e3be9dc9d451f310a4'),
    }.items()}
    di = row('5etools-src/data/class/class-cleric.json', '/classFeature/39',
             '81475432e6f87cfffaf98869c590aadaf01f4d8d12fd40c5d6b2a0e43f4a8c3d')
    spells = {}
    for name in SPELLS:
        r = rules['rules']['XPHB:' + name]
        ref = r['ref']
        obj = at(src.read(ref['path']), ref['pointer'])
        require(obj['source'] == 'XPHB' and obj['name'] == name and sha(encode(obj)) == r['objectSha256'],
                'changed approved spell print')
        spells[name] = {**r, 'time': obj['time']}
    return dict(sourceCommit=src.commit, rules=refs, spells=spells, intervention=di,
                items={'plague:eat-berry': spells['Goodberry']['ref'],
                       'plague:administer': rules['rules']['XDMG:Using a Potion']['ref']})


def session(host):
    # Specialize ambiguous declarations BEFORE planning. Each ticket retains the
    # concrete declaration used by both #plan and #matches at raw start.
    anchor = b'    const plan = this.#plan(actorId, adapter, attempt, own);'
    host = once(host, anchor, b'''    if(adapter.id==='plague:cast' && attempt.route==null){
      const claims=adapter.castClaims(actorId,attempt);
      return Object.freeze(claims.flatMap(claim=>this.quotes(actorId,{...attempt,...claim})));
    }
''' + anchor + b'''
    if(plan.castingMagic && this.#occupiedBy(actorId,'exclusive'))return Object.freeze([]);''')

    # A real scheduled turn within an exclusive cast belongs to the same job:
    # run the normal turn lifecycle, then spend its main before returning control.
    # Don't create turns just because time passed. No exception for other jobs.
    anchor = b'        const r=this.#closed?'
    host = once(host, anchor, b'''        const casting=[...this.#active.values()].find(a=>a.actorId===e.actorId && a.plan.castingMagic);
''' + anchor)
    host = once(host, b"occupied:this.#occupiedBy(e.actorId,'exclusive')",
                b"occupied:!casting && this.#occupiedBy(e.actorId,'exclusive')")
    anchor = b"        if(r.ok)this.#emit('own-turn-start'"
    host = once(host, anchor, b'''        if(r.ok && casting){
          this.#turnAuthority.actionStarted(e.actorId,casting.plan);
          this.#emit('continued-magic',{actorId:e.actorId,actionId:casting.id,turn:r.turn,sourceRef:casting.plan.castingMagic});
        }
''' + anchor)
    # Check the actual body at entry and after effects, before completing any
    # due work. Interruption uses the normal cleanup/occupancy path, not a
    # failed resolve that would leave the casting reservation on the body.
    anchor = b'  advanceTo(to) {'
    host = once(host, anchor, b'''  #checkCasting(){
    for(const a of this.#active.values())if(a.plan.castingMagic && !a.adapter.castingContinues(a.actorId,a.id))
      this.#cancel(a,'unable to continue casting with concentration',a.plan.castingMagic);
  }
''' + anchor)
    for anchor in [b'      let t;\n      while ((t = this.#soon())', b'        for (const a of this.#active.values()) if (a.due === t)']:
        indent = anchor[:len(anchor)-len(anchor.lstrip())]
        host = once(host, anchor, indent + b'this.#checkCasting();\n' + anchor)
    # A raw start(ticket) must not overtake a point, nor may a point pay before a
    # previously started operation due now has settled. No implicit query flush.
    anchor = b"      requireThat(!this.#world.some(w => w.at === this.#now)"
    host = once(host, anchor, b"""      requireThat(![...this.#active.values()].some(a=>a.plan.actionPoint ||
        (q.plan.actionPoint && a.due===this.#now)), 'advance pending completion before action point ordering');
""" + anchor)
    for anchor, plan in [(b'sourceRef: adapter.sourceRef});\n      this.#quotes.set', b'plan'),
                         (b'occupancy: a.plan.occupancy ?? null, quotedVersion:', b'a.plan')]:
        host = once(host, anchor, b'...('+plan+b'.actionPoint ? {actionPoint:'+plan+b'.actionPoint} : {}), '+anchor)
    # Only the installed meal adapter owns these receipts. Inventory-only hosts
    # using this edition have no meal work. Use normal elapsed-time cancellation.
    anchor = b'  #soon() {'
    host = once(host, anchor, b'''  #checkMeals(){
    const meal=this.#adapters.get('plague:meal');
    meal?.checkMeals((id,reason)=>{
      const a=this.#active.get(id);
      requireThat(a?.adapter===meal,'missing live dedicated meal');
      this.#cancel(a,reason,'P2:dedicated-meal');
    });
  }
''' + anchor)
    # Local paths already have integral-second contact events; a road has no
    # such heartbeat. Only sample extra seconds while reserved stock is moving.
    anchor = b'    for (const w of this.#world) t = Math.min(t, w.at);'
    host = once(host, anchor, b"    if(this.#adapters.get('plague:meal')?.movingStock())t=Math.min(t,this.#now+1);\n" + anchor)
    host = once(host, b'this.#flushMechanisms(); return fn();',
                b'this.#flushMechanisms(); this.#checkMeals(); const result=fn(); this.#checkMeals(); return result;')
    # Check the reached position, then each committed effect, not just the end
    # of a batch (a same-instant later effect could restore a lost condition).
    host = once(host, b'        for (const w of due) this.#runWorld(w);',
                b'        this.#checkMeals();\n        for (const w of due) {this.#runWorld(w); this.#checkMeals();}')
    host = once(host, b'if (a.due === t) this.#complete(a);',
                b'if (a.due === t) {this.#complete(a); this.#checkMeals();}')
    host = once(host, b'        this.#runOwnTurns(t);', b'        this.#runOwnTurns(t);\n        this.#checkMeals();')
    return host
