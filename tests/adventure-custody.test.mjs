import {strict as assert} from 'node:assert';
import test from 'node:test';
import {policy, observable, influence, bite} from '../strength/adventure/custody_rules.mjs';

const gap=(a,b)=>5*Math.max(Math.abs(a[0]-b[0]),Math.abs(a[1]-b[1]));
const left=[0,0], wolf=[2,1], ally=[3,1];
const row={point:wolf,near:[{point:ally}]};

test('Seeing the wolf and seeing the endangered person are both required',()=>{
  assert.deepEqual(observable(left,[row],gap,()=>true),[row]);
  for(const excluded of [wolf,ally]){
    assert.deepEqual(observable(left,[row],gap,(a,b)=>b!==excluded),[]);
  }
  assert.deepEqual(observable(left,[row],gap,()=>true,5),[]);
});

test('An observer does not use a dying creature’s hidden state',()=>{
  const hidden=new Proxy({point:ally},{get(o,k){assert.equal(k,'point');return o.point}});
  assert.equal(observable(left,[{point:wolf,near:[hidden]}],gap,()=>true).length,1);
});

test('Willingness, friendly attitude, training and a refusal to intervene are distinct',()=>{
  assert.equal(policy('quiet').snap,false);
  assert.ok(!policy('loose').cue&&!policy('loose').cost);
  assert.throws(()=>policy('automatic-capture'));
  assert.ok(policy('willing').cost);
  assert.ok(policy('signal').cue&&!policy('signal').wait);
  assert.ok(policy('delayed').wait);
  assert.equal(influence(policy('willing'),[]),true);
  assert.throws(()=>influence(policy('attempt'),[]));
  assert.throws(()=>influence(policy('signal'),[20]));
});

test('Wisdom 8 without proficiency succeeds on 16 through 20',()=>{
  const faces=Array.from({length:20},(_,i)=>i+1);
  assert.equal(faces.filter(x=>influence(policy('attempt'),[x])).length,5);
  assert.equal(faces.flatMap(x=>faces.filter(y=>influence(policy('trust'),[x,y]))).length,175);
});

test('A bite at five feet still checks AC before critical damage',()=>{
  assert.deepEqual(bite([10,2],18,[4,4,4,4]),{hit:false,amount:0});
  assert.deepEqual(bite([1,1],5,[1,1,1,1]),{hit:false,amount:0});
  assert.deepEqual(bite([10,14],18,[1,2,3,4]),{hit:true,amount:12});
  assert.deepEqual(bite([20,3],30,[1,1,1,1]),{hit:true,amount:6});
  assert.throws(()=>bite([12,11],13,[1,1]));
});
