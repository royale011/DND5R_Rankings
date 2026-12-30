import {test} from 'node:test';
import assert from 'node:assert/strict';
import {option,assign,fits,fireResponse} from '../strength/adventure/horizon_policy.mjs';
import {segments,passageEdge,walkLeg,layout,seen,offset,inverse} from '../strength/adventure/horizon_map.mjs';

test('Reserve identifies loss of a requested capacity, not price or number of spell names',()=>{
  const wiz=option('wizard',[5,4,4],[4,3,3,3,2]),pact=option('warlock',[5],[0,0,0,0,2]);
  assert.deepEqual(wiz.pay,[4,4]);
  assert.deepEqual(pact.remaining,[0,0,0,0,0]);
  assert.equal(option('warlock',[5,5],[0,0,0,0,1]),null);
  assert.equal(option('wizard',[4],[0,0,0,1,2]),null);
  assert.deepEqual(option('wizard',[5,4],[0,0,0,1,1]).pay,[4,5]);
  assert.ok(!fits([0,0,0,2,1],[4,5,5]));
  assert.ok(fits([0,0,0,0,1],[4]));
  assert.equal(assign('save-book',[wiz,pact]),pact);
  assert.equal(assign('save-pact',[pact,wiz]),wiz);
  // A paid eye can leave a single usable volunteer. No one gets a picture
  // from merely having heard the word "teleport".
  assert.equal(assign('save-book',[null,wiz]),wiz);
  assert.equal(assign('save-pact',[null,null]),null);
  const plenty=option('wizard',[4,5],[4,3,3,4,2]);
  assert.equal(assign('save-book',[pact,plenty]),plenty);
  assert.throws(()=>assign('save-book',[wiz,wiz]));
  assert.throws(()=>option('wizard',[3],[0,0,4]));
});

test('Survey is a series of paid legs, ground cannot cross the closed door or follow over the acid',()=>{
  const zones={},paths=[['fire-safe','sea',5],['cove','B6-entry',30],['B6-entry','B13-entry',1200]];
  layout(zones,paths);
  let ft=0;
  for(const [i,s] of segments.entries()){
    assert.equal(s.from,i?segments[i-1].to:'cove');
    assert.ok(s.feet>0&&s.feet<=30);
    ft+=s.feet;
  }
  assert.equal(ft,742);
  assert.equal(segments.length,33);
  assert.equal(segments.at(-1).to,'B13-entry');
  assert.ok(Math.hypot(...offset)>435&&Math.hypot(...offset)<438);
  assert.deepEqual(offset.map((x,i)=>x+inverse[i]),[0,0,0]);
  const route=['cove',...walkLeg('cove','B6-room')];
  assert.deepEqual([...route].reverse(),['B6-room',...walkLeg('B6-room','cove')]);
  assert.equal(paths.filter(([a,b])=>passageEdge(a,b)).length,1);
  for(const [a,b] of paths)assert.equal(passageEdge(a,b),passageEdge(b,a));
  assert.ok(paths.every(([a,b])=>!a.startsWith('B9')&&!b.startsWith('B9')));
  assert.ok(!paths.some(([a,b])=>a==='cove'&&b==='B6-entry'));
  assert.equal(segments.filter(s=>seen(s,'exposed').some(x=>x.sight)).length,7);
  assert.ok(segments.flatMap(s=>seen(s,'screened')).every(x=>x.totalCover&&x.sight===false));
  assert.ok(segments.flatMap(s=>seen(s,'unmeasured')).every(x=>x.sight===null));
});

test('Outside duty allows actual prepared rain and one appeal',()=>{
  const response=fireResponse('outside',()=>{throw Error('inside duty');},true);
  const visible={fireOut:false};
  const cue={adapterId:'cast:Create or Destroy Water',target:'center',rank:3,route:'slot'};
  const cleric={observation:{visible,actorId:'cleric'},attempts:[cue]};
  assert.equal(response(cleric),cue);
  assert.equal(response({...cleric,attempts:[]}),null);
  const call={adapterId:'rally',skill:'Persuasion'};
  const speaker={observation:{visible,actorId:'warlock'},attempts:[call]};
  assert.equal(response(speaker),call);
  assert.equal(response(speaker),null);
});
