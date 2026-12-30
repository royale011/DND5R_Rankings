import assert from 'node:assert/strict';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {gzipSync} from 'node:zlib';
import {createHash} from 'node:crypto';
const [folder,requests]=process.argv.slice(2);
const load=k=>import(pathToFileURL(resolve(folder,'adventure',k+'.mjs')));
const {openAmbush,playAmbush,times}=await load('ambush'),{during}=await load('field_picker');
const ids=['wizard','cleric','warlock','rogue'];
const hash=a=>createHash('sha256').update(JSON.stringify(a)).digest('hex');
function run(q){
  const {seed,level,post}=q;
  const t=openAmbush({seed,level,policy:post?'refuse':'parley',deal:q,returnMode:'adaptive'});
  const opening=playAmbush(t,{finish:false,returnGuide:true});
  assert.deepEqual(opening.coverage.executionFaults,[]);
  const prefix=t.session.audit();
  const ask=prefix.find(e=>e.detail?.action===(post?'refuse-parley':'parley-unbound'));
  const before=prefix.findLast(e=>e.type==='native-step');
  const snap=(v,id)=>[v[id].state.hp,!!v[id].state.dead,v[id].state.slots];
  const first=ids.map(id=>snap(before.after,id));
  const reply=ask&&!post?ids.map(id=>snap(ask.after,id)):null;
  const start=opening.at;
  const branch=t.referee.negotiate();
  t.player.wait(times.horizon);
  const end=t.result(), audit=t.session.audit(),tail=audit.slice(prefix.length);
  assert.deepEqual(end.coverage.executionFaults,[]);
  assert.equal(end.coverage.rankEligible,false);
  const goals=end.score.parts.map(z=>z.value);
  const delivered=end.guide.at==='village'&&!end.guide.dead;
  assert.equal(goals[1]===true,delivered);
  if(branch.reason==='delivered')assert.ok(delivered);
  if(post&&opening.battle.h6.lost===false)assert.ok(!branch.log.some(e=>e.type==='terms'));
  if(branch.reason==='delivered')assert.ok(branch.log.some(e=>e.type==='presented'));
  const pays=tail.filter(e=>e.type==='native-step').flatMap(e=>e.payments.map(p=>[e.at,p.actorId,p.spell,p.rank,p.family]));
  const moves=tail.flatMap(e=>(e.effects??[]).filter(f=>f.kind==='custody'||f.kind==='transfer')
     .map(f=>[e.at,e.type,e.adapterId,f.entityId??f.ids,f.fromHolder??f.from??null,f.toHolder??f.to??null]));
  const stamps=tail.filter(e=>e.detail?.room||e.detail?.action||e.type==='completion'||e.type==='payment')
    .map(e=>[e.at,e.type,e.adapterId,e.actorId,e.detail??null,e.payment?.paid??false]);
  return {q,start,first,reply,asked:ask?.at??null,lost:!!opening.battle.h6.lost,posture:opening.battle.h6.gap??null,
    answered:!!ask,chief:opening.battle.enemies.find(e=>e.id==='Yeemik').alive,
    chiefHP:opening.battle.enemies.find(e=>e.id==='Yeemik').hp,
    guideBefore:opening.guide,original:opening.score.parts.map(z=>z.value),
    ...branch,goals,delivered,guide:end.guide,at:end.at,
    atEnd:times.horizon,final:ids.map(id=>[id,t.session.position(id).at]),
    remaining:t.party.actors.map(m=>[m.id,m.actor.hp,!!m.actor.dead,m.actor.slots,m.actor.hd]),
    pays,moves,steps:stamps,proof:hash([stamps,pays,moves]),rankEligible:false};
}
for(const q of JSON.parse(requests)){
  try{
    const {result,rolls}=during(q.seed,'1A',()=>run(q));
    console.log(JSON.stringify(gzipSync(JSON.stringify({...result,rolls})).toString('base64')));
  }catch(e){throw Error(JSON.stringify(q)+' '+e.stack)}
}
