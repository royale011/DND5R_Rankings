"""Pin the Cold-generated own-turn call graph and install the optional Session lane."""
from pathlib import Path
import json
import os
import shutil

from .live_pilot import HERE, ROOT, encode, sha, write
from .native_edition import once

BOOK = '5etools-src/data/book/book-xphb.json'
RULES = {
    'combatRounds': ('/bookData/0/data/1/entries/16/entries/2', 'ed6421d513d600c56dc4648600d2ab8280218473154d51fcb77685198d7297ff'),
    'yourTurn': ('/bookData/0/data/1/entries/16/entries/2/entries/3', '6a1b6865160ad0a0cc00a4dfd506353b03ec046347c255f44a1ced8610406040'),
    'bonusAction': ('/bookData/0/data/1/entries/13/entries/4', '4b5d88c4bcb716cb6fe7f9b52811d1c369e891c2f4a9508c439baca87ca5e9fc'),
    'reaction': ('/bookData/0/data/1/entries/13/entries/5', 'be70e72e112bba32c572b4369cc24cca70dacaacbc4390a3b29d14eac2c96022'),
    'slotPerTurn': ('/bookData/0/data/7/entries/3/entries/4/entries/1', 'b79ea9119c79f1287ca850bf353d285d89e26366169176c06e59c8956e9f9ba7'),
}
ROUND = b'  round() {beginTurn(this);this.bonus=true;this.react=true;this.slotTurn=false;}'
HEALING = 'a612fe03dba5967c8621b93d25a7abd7b57936d1015e134835c28a769e92e48a'


def evidence(root, actor_path, *, parent=None):
    actors = (root/actor_path).read_bytes()
    healing_path = Path(actor_path).with_name('healing.mjs').as_posix()
    healing = (root/healing_path).read_bytes()
    if (actors.splitlines().count(ROUND) != 1 or
            actors.splitlines().count(b"import {beginTurn,damageAfterBarrier,resolvePrayer} from './healing.mjs';") != 1 or
            sha(healing.replace(b'\r\n', b'\n')) != HEALING):
        raise ValueError('unreviewed Cold Actor.round / beginTurn / endTurn')
    book = (ROOT/BOOK).read_bytes()
    parsed = json.loads(book)
    refs = {}
    for key, (ptr, expected) in RULES.items():
        row = parsed
        for part in ptr[1:].split('/'):
            row = row[int(part)] if isinstance(row, list) else row[part]
        if sha(encode(row)) != expected:
            raise ValueError('unreviewed XPHB turn rule: '+key)
        refs[key] = dict(sourceId=f'XPHB:{BOOK}#{ptr}', path=BOOK, pointer=ptr, sha256=sha(book),
                         rowSha256=expected, name=row['name'])
    return dict(rules=refs, cadenceSeconds=6, timing='authored exploration action windows; not general out-of-combat turns',
                actor=dict(path=actor_path, sha256=sha(actors), symbol='Actor.round', methodSha256=sha(ROUND)),
                healing=dict(path=healing_path, sha256=sha(healing), symbols=['beginTurn','endTurn']),
                **({'parent': parent} if parent is not None else {}))


def binding(actors, healing, refs):
    # The paths resolve to the exact parent/installed modules verified by the
    # enclosing edition loader. No authority-provided replacement turn hook.
    return (f'import {{bindOwnTurns}} from "./turn_authority.mjs";\n'
            f'import {{Actor}} from {json.dumps(actors)};\n'
            f'import {{endTurn}} from {json.dumps(healing)};\n'.encode() +
            b'const evidence='+encode(refs)+b';\n'+
            b'export const registerOwnTurns=party=>bindOwnTurns({party,Actor,endTurn,evidence});\n')


def install_battle(dest, adv, actor_path):
    def ref(path):
        return os.path.relpath(dest/path, adv).replace(os.sep, '/')
    refs = evidence(dest, actor_path)
    shutil.copyfile(HERE/'turn_authority.mjs', adv/'turn_authority.mjs')
    write(adv/'own-turn-binding.mjs', binding(ref(actor_path), ref(refs['healing']['path']), refs))
    return refs


def battle_dispatch(source):
    # Exact native own-turn call, after the source's death-save/skip decisions.
    # No guessed initiative index, ownerTurns delta, or rerun of the turn.
    source = once(source, b'      a.round();', b'      if(commonClock)o.onOwnTurn?.(a);\n      a.round();')
    # Registered work/scene handlers own their lost-action receipts. The
    # default dispatcher must also honor normalized positive-HP incapacity;
    # native start/end-turn bookkeeping still executes through try/finally.
    anchor = b'      if(o.operate&&o.operate(day,index,r,alive))continue;'
    return once(source, anchor, anchor+b'\n      if(a.incapacitated||a.special?.incapacitated)continue;')


def battle_clock(source):
    source = once(source, b'operations=[],npcRegistry=null', b'operations=[],npcRegistry=null,ownTurns=null')
    source = once(source, b'    open({zone,names', b'    permitsEntry:()=>ownTurns?.permitsNative()??true,\n    open({zone,names')
    return once(source, b'{...dispatch,uncannyDodgeVisibility},true',
                b'{...dispatch,uncannyDodgeVisibility,onOwnTurn:a=>ownTurns?.nativeStart(a,seconds)},true')


def battle_entry(source):
    source = once(source, b'  const native=nativeDayClock({day,members:roster,',
                  b'  const ownTurns=registerOwnTurns(party);\n  const native=nativeDayClock({day,members:roster,ownTurns,')
    source = once(source, b"'nativeClock','knowledgeView'", b"'nativeClock','knowledgeView','turnAuthority'")
    return once(source, b'    nativeClock,adapters:', b'    nativeClock,turnAuthority:ownTurns,adapters:') + b"\nimport {registerOwnTurns} from './own-turn-binding.mjs';\n"


def obstacle_entry(source):
    source = once(source, b'scene=exampleScene(),members,seed=924', b'scene=exampleScene(),members,seed=924,turnEvents=[]')
    start = b'  session=new AdventureSession({sourceSnapshot:party.sourceSnapshot,'
    stop = b'\n    entities:[...equipment,...scene.entities]'
    if source.count(start) != 1 or source.count(stop) != 1:
        raise ValueError('unreviewed obstacle Session enrollment')
    old = source[source.index(start):source.index(stop)]
    source = once(source, old, b'''  const {registerOwnTurns}=await import('./own-turn-binding.mjs');
  const turnAuthority=registerOwnTurns(party);
  session=new AdventureSession({sourceSnapshot:party.sourceSnapshot,turnAuthority,turnEvents,deadline:scene.deadline??null,
    actors:party.actors.map(a=>({id:a.id,identity:a.identity,zone:members.find(m=>m.id===a.id).zone,io:a.io})),
    finishRest(req){
      const a=party.actors.find(m=>m.id===req.actorId);
      check(req.expectedVersion===a.io.snapshot().version,'stale rest');
      const r=party.rests.apply(party.rests.finish(a.id).recovery);check(r.status==='applied','no actual recovery');restEvents.set(req.actionId,r.event);
      return {ok:true,recovery:r.event.recoveryEvidence,completionEvent:r.event};},''')
    source = once(source, b'    binding.scheduleExpiry(session,d,cast,end);', b'    binding.scheduleExpiry(session,d,cast,end,scene.deadline?.at);')
    source = once(source, b'    quotes:(id,d)=>session.quotes(id,d),party,', b'    session,quotes:(id,d)=>session.quotes(id,d),party,')
    return once(source, b'/** Standalone workshop API. Only its Session-specific rest callback needs a\n * forwarding IO. Composed bindings leave both rest and turns to their owner. */',
                b'/** Standalone workshop. Authority schedules turns on its Session, not in view. */')


def session(source, *, native=False, standalone=False):
    # Keep the base Session and unrelated addressed schedulers unchanged.
    b = once(source, b'  #now = 0;', SESSION_FIELDS + b'\n  #now = 0;')
    b = once(b, b'worldEvents = []})', b'worldEvents = [], turnAuthority = null, turnEvents = [], finishRest = null})')
    b = once(b, b'    for (const w of worldEvents) this.schedule(w);', b'''    for (const w of worldEvents) this.schedule(w);
    this.#turnAuthority = turnAuthority;
    this.#finishRest = finishRest;
    turnAuthority?.attach([...this.#actors.values()],()=>this.#now);
    for (const turn of turnEvents) this.scheduleOwnTurn(turn);''')
    b = once(b, b'    const a = {actorId, adapter, attempt, plan};', b'''    if(this.#turnAuthority?.actionAllowed(actorId,plan)===false)return Object.freeze([]);
    const a = {actorId, adapter, attempt, plan};''')
    b = once(b, b'version: own.version, start: this.#now});',
             b'version: own.version, start: this.#now, turn: this.currentTurn(actorId)});')
    b = once(b, b'      const rechecked = this.#plan', b'''      requireThat(!this.#turnQueue.some(e=>e.at===this.#now),'advance due own-turn events before starting');
      requireThat(q.turn===this.currentTurn(q.actorId),'stale own-turn quote');
      requireThat(this.#turnAuthority?.actionAllowed(q.actorId,q.plan)!==false,'no current exploration action window');
      const rechecked = this.#plan''')
    b = once(b, b'      this.#active.set(a.id, a);', b'''      this.#turnAuthority?.actionStarted(a.actorId,a.plan);
      this.#active.set(a.id, a);''')
    b = once(b, b'    for (const w of this.#world) t =', b'''    if(this.#turnAuthority)t=Math.min(t,this.#turnAuthority.closingAt());
    if(this.#turnQueue.length)t=Math.min(t,this.#turnQueue[0].at);
    for (const w of this.#world) t =''')
    # Deadline, world changes, initiative and completions take precedence.
    b = once(b, b'        for (const a of this.#active.values()) if (a.due === t) this.#complete(a);',
             b'''        for (const a of this.#active.values()) if (a.due === t) this.#complete(a);
        this.#runOwnTurns(t);''')
    if native:
        b = once(b, b"        requireThat(!this.#nativeLane,'overlapping native encounters');",
                 b"        requireThat(!this.#nativeLane,'overlapping native encounters');\n"
                 b"        requireThat(this.#nativeClock.permitsEntry?.()!==false,'exploration turn has not elapsed');")
    if standalone:
        b = once(b, b"if (q.plan.rest) callback(this.#actor(q.actorId).io, 'finishRest');",
                 b"if (q.plan.rest && !this.#finishRest) callback(this.#actor(q.actorId).io, 'finishRest');")
        b = once(b, b"const r = data(callback(this.#actor(a.actorId).io, 'finishRest')(data(",
                 b"const r = data((this.#finishRest ?? callback(this.#actor(a.actorId).io, 'finishRest'))(data(")
    return b


SESSION_FIELDS = b'''  #turnAuthority = null;
  #turnQueue = [];
  #finishRest = null;
  ownTurnEvidence(){return this.#turnAuthority ? data(this.#turnAuthority.evidence) : null;}
  currentTurn(actorId){return this.#turnAuthority?.currentTurn(actorId)??null;}
  lastOwnTurn(actorId){return this.#turnAuthority?.lastOwnTurn(actorId)??null;}
  nextOwnTurnAt(actorId){
    requireThat(this.#turnAuthority?.has(actorId),'actor has no own-turn authority');
    return Math.max(this.#now,this.#turnAuthority.nextOwnTurnAt(actorId));
  }
  scheduleOwnTurn(event){
    return this.#write(()=>{
      const e=data(event);
      requireThat(e && Object.keys(e).length===3 && this.#turnAuthority?.has(e.actorId) && name(e.sourceRef) &&
        seconds(e.at) && seconds(e.at+6) && e.at>=this.#now && !this.#closed && e.at<(this.#deadline?.at??Infinity),
        'invalid trusted own-turn schedule');
      requireThat(!this.#turnQueue.some(q=>q.actorId===e.actorId && q.at===e.at),'duplicate scheduled own turn');
      this.#turnAuthority.manage(e.actorId);
      this.#turnQueue.push(e);this.#turnQueue.sort((a,b)=>a.at-b.at);
    });
  }
  #runOwnTurns(at){
    if(!this.#turnAuthority)return;
    const fault=(e,error)=>{
      const f={...e,at,adapterId:'own-turn',reason:errorText(error)};
      this.#faults.push(f);this.#emit('own-turn-gap',f);
    };
    for(const id of this.#turnAuthority.ending(at,this.#closed)){
      const fields={actorId:id,sourceRef:this.#turnAuthority.evidence.rules.yourTurn.sourceId};
      try{this.#emit('own-turn-end',{...fields,turn:this.#turnAuthority.close(id)});}
      catch(e){fault(fields,e);}
    }
    while(this.#turnQueue[0]?.at===at){
      const e=this.#turnQueue.shift();
      try{
        const before=this.#snapshot(e.actorId);
        const r=this.#closed?{ok:false,reason:'deadline'}:this.#turnAuthority.start(e.actorId,at,{
          occupied:this.#occupiedBy(e.actorId,'exclusive'),able:this.#able(before)});
        if(r.ok)this.#emit('own-turn-start',{...e,turn:r.turn,before,after:this.#snapshot(e.actorId)});
        else this.#emit('own-turn-skipped',{...e,reason:r.reason});
      }catch(error){fault(e,error);}
    }
    if(this.#closed)this.#turnQueue=[];
  }'''
