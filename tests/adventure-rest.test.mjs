import test from 'node:test';
import assert from 'node:assert/strict';
import {RestAuthority} from '../strength/adventure/rest.mjs';
const H=3600;
function fixture(last=-16*H){
  let now=0;const calls=[],health={hp:5,dead:false},revisions={a:0,b:0};
  const r=new RestAuthority({clock:()=>now,health:()=>health,revision:id=>revisions[id],
    recover:x=>{calls.push(x);revisions[x.actorId]++;return {ok:true,evidence:{callback:true}};},
    actors:[{id:'a',lastLongRestFinished:last},{id:'b',lastLongRestFinished:null}]});
  return {r,calls,health,revisions,at:n=>{now=n;}};
}
test('actual eight-hour period and sixteen-hour start gate; callbacks run once',()=>{
  const {r,at,calls}=fixture();r.begin('a','long');at(6*H);r.activity('a','light');at(8*H);
  const end=r.finish('a');assert.equal(end.status,'finished');assert.equal(calls.length,0);
  const done=r.apply(end.recovery);assert.equal(calls.length,1);assert.equal(done.event.kind,'long-rest');
  r.consume(done.event,'preparation');r.consume(done.event,'recovery-observers');
  assert.throws(()=>r.consume(done.event,'preparation'),/already consumed/);
  assert.throws(()=>r.apply(end.recovery),/already attempted/);
  assert.throws(()=>r.consume({...done.event},'preparation'),/foreign/);
  at(24*H-1);assert.throws(()=>r.begin('a','long'),/16 hours/);
  at(24*H);r.begin('a','long');
});
test('unfinished rest and an interrupted short rest never grant a swap',()=>{
  const {r,at,calls}=fixture();r.begin('a','long');at(H-1);
  assert.equal(r.finish('a').status,'unfinished');r.abandon('a');
  r.begin('a','short');at(2*H-2);
  assert.equal(r.interrupt('a',{kind:'damage',damage:1,sourceRef:'fixture:hit'}),null);
  assert.equal(calls.length,0);
});
test('long interruption can earn short benefits and resume with an additional hour',()=>{
  const {r,at,calls}=fixture();r.begin('a','long');at(2*H);
  const short=r.interrupt('a',{kind:'initiative',sourceRef:'fixture:ambush'});
  assert.equal(r.apply(short).event.kind,'short-rest');
  at(2*H+60);r.resume('a');at(9*H+60);
  const long=r.finish('a');assert.equal(long.status,'finished');
  assert.equal(r.apply(long.recovery).event.kind,'long-rest');assert.equal(calls.length,2);
});
test('multiple interruptions retain real rest progress and charge each extra hour',()=>{
  const {r,at}=fixture();r.begin('a','long');at(H);
  r.apply(r.interrupt('a',{kind:'spell',spellLevel:1,sourceRef:'fixture:spell'}));
  at(H+60);r.resume('a');at(3*H+60);
  r.apply(r.interrupt('a',{kind:'initiative',sourceRef:'fixture:alarm'}));
  at(3*H+120);r.resume('a');at(9*H+120);assert.equal(r.finish('a').status,'unfinished');
  at(10*H+120);assert.equal(r.finish('a').status,'finished');
});
test('cantrip and zero damage do not interrupt; actual damage and leveled spells do',()=>{
  const {r,at}=fixture();r.begin('a','long');at(10);
  assert.equal(r.interrupt('a',{kind:'spell',spellLevel:0,sourceRef:'fixture:cantrip'}),null);
  assert.equal(r.interrupt('a',{kind:'damage',damage:0,sourceRef:'fixture:blocked'}),null);
  assert.ok(r.state('a').active);
  assert.equal(r.interrupt('a',{kind:'damage',damage:1,sourceRef:'fixture:damage'}),null);
  assert.equal(r.state('a').active,null);assert.ok(r.state('a').paused);
});
test('actor histories, sleep requirements and invalid inputs are independent',()=>{
  const {r,at,health}=fixture(0);assert.throws(()=>r.begin('a','long'),/16 hours/);
  r.begin('b','long',{activity:'light'});at(2*H);r.activity('b','sleep');at(8*H);
  assert.equal(r.finish('b').status,'finished');assert.equal(r.state('a').lastLongRestFinished,0);
  assert.throws(()=>r.apply({}),/foreign/);health.hp=0;assert.throws(()=>r.begin('b','short'),/1 HP/);
});

test('stale completion cannot refill later expenditure',()=>{
  const {r,at,revisions,calls}=fixture();r.begin('a','short');at(H);
  const done=r.finish('a');revisions.a++;
  assert.throws(()=>r.apply(done.recovery),/stale recovery/);assert.equal(calls.length,0);
  assert.throws(()=>r.apply(done.recovery),/already attempted/);
});
test('clock reversal and skipped exertion are rejected',()=>{
  const {r,at}=fixture();r.begin('a','long');at(60);r.sync('a');
  at(59);assert.throws(()=>r.begin('b','short'),/monotone/);
  at(60);r.activity('a','exertion');assert.equal(r.nextBoundary('a'),3660);
  at(3661);assert.throws(()=>r.sync('a'),/skipped/);
});
