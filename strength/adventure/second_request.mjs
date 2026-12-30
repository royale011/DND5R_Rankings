// Two fully sealed versions. No actor is handed a refusal they could not hear.
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';

const [before,after,n,offset='0']=process.argv.slice(2);
const T='trade-authority', H='hostage-authority';
const W='Wizard', B='Bard', S='Sorcerer';
const call=(h,id,d)=>{const seat=h.seat(id);return seat.start(seat.quote(d)).due;};
const act=(h,id,adapterId,args)=>h.advance(call(h,id,{adapterId,...args}));
const ask=(target,request)=>({adapterId:'urge',approach:'persuade',target,request});
const proposal=ask(T,'trade');
const load=dir=>import(pathToFileURL(dir+'/adventure/parley.mjs'));
function trial({openParley,times},arm,seed,attitude,plan,batch){
  const h=openParley({seed,attitude},plan==='overlap'?W:plan==='reverse'?B:null);
  const urge=(id,request)=>h.advance(call(h,id,request));
  const market=id=>act(h,id,'walk',{to:'market'});
  if(plan==='terms')act(h,B,'take-bond',{item:'toll-bond'});
  act(h,S,'take-bond',{item:'asylum-writ'});
  h.advance(times.dawn);
  market(W);
  if(plan==='lead'){
    market(B);
    urge(B,proposal);
  }else if(plan==='overlap'||plan==='reverse'){
    market(B);
    const [first,second]=plan==='overlap'?[W,B]:[B,W];
    const at=call(h,first,proposal);
    assert.equal(call(h,second,proposal),at);
    h.advance(at);
  }else{
    urge(W,proposal);
    if(plan!=='single'){
      // A later speaker deliberately missed the first encounter.
      market(B);
      assert(!h.seat(B).view().facts.some(f=>f.subject===T&&f.predicate==='trade'));
      if(plan==='terms')act(h,B,'offer-bond',{target:T});
      const t=h.now();
      urge(B,proposal);
      assert.equal(h.now(),t+6);
    }
  }
  // A different request must still be possible. Check actual withdrawal
  // and release all the way through inspection, not just the answer.
  urge(W,ask(T,'ceasefire'));
  h.advance(times.second);
  market(S);
  act(h,S,'walk',{to:'yard'});
  act(h,S,'offer-bond',{target:H});
  urge(S,ask(H,'release'));
  urge(S,ask(H,'ceasefire'));
  h.advance(times.end);
  const {notes,objectives:o}=h.report();
  assert.equal(o.status,'verified');
  assert.deepEqual(o.executionFaults,[]);
  const replies=notes.filter(t=>t.kind==='reply'&&t.request==='trade');
  const vote=notes.find(t=>t.kind==='reply'&&t.target===T&&t.request==='ceasefire');
  assert.equal(replies.length,['single','lead'].includes(plan)?1:2);
  assert.equal(replies[0].check.modifier,replies[0].actor===B?17:-1);
  assert.equal(replies[0].check.dc,16);
  if(arm==='shared'&&['repeat','overlap','reverse'].includes(plan)){
    assert.equal(replies[1].repeated,true);
    assert.equal(replies[1].accepted,replies[0].accepted);
    assert.equal(replies[1].check,null);
  }
  const parts=Object.fromEntries(o.parts.map(t=>[t.id,+t.value]));
  assert.equal(parts.hostage,1);
  return {seed,batch,attitude,plan,arm,first:+replies[0].accepted,
    who:replies[0].actor,rolls:replies.filter(t=>t.check).length,
    again:+!!replies[1]?.repeated,
    next:vote.check?.faces.join('/')??'willing',...parts,rankEligible:false};
}
const programs={personal:await load(before),shared:await load(after)};
// An arbitrary dispatch order must never silently choose a representative.
if(Number(offset)===0)for(const nominated of [null,B]){
  const h=programs.shared.openParley({seed:1},nominated);
  h.advance(programs.shared.times.dawn);
  for(const id of [W,B])act(h,id,'walk',{to:'market'});
  const due=call(h,W,proposal);
  assert.equal(due,call(h,B,proposal));
  h.advance(due);
  assert.throws(()=>h.report(),/designate one speaker/);
}
for(const batch of [0,1])for(let i=0;i<Number(n);++i)
  for(const attitude of ['hostile','indifferent','friendly'])
    for(const plan of ['single','repeat','overlap','terms','lead','reverse'])
      for(const [arm,program] of Object.entries(programs)){
        const seed=(batch?38174581:37754101)+i+Number(offset);
        console.log(JSON.stringify(trial(program,arm,seed,attitude,plan,batch)));
      }
