import {test} from 'node:test';
import assert from 'node:assert/strict';
import {survey,decide,sight} from '../strength/adventure/niche_rules.mjs';

const floor=Array.from({length:9*9},(_,i)=>[18+i%9,9+Math.floor(i/9)]);
const guards=[{id:'Klarg',kind:'Bugbear',at:[24,14]},{id:'Ripper',kind:'Wolf',at:[23,14]},
 {id:'guard-b',kind:'Goblin',at:[25,13]}];
const members=['rogue','wizard','cleric'].map(id=>({id,fit:true,aid:false}));
const setup={seed:3,grid:'square',floor,head:'rogue',perception:3,stealth:7,mail:false,guards,warning:false,
 cues:{aware:[],traces:[]},members,mode:'embers',policy:'regular'};
const find=(pred,patch={})=>{
 for(let seed=1;seed<500;seed++){
  const x=survey({...setup,seed,...patch});
  if(pred(x))return x;
 }
 throw Error('no matching input');
};

test('an observer behind stone does not see through two closed corners',()=>{
 assert.ok(!sight([[0,0],[1,1]],[0,0],[1,1]));
 assert.ok(sight([[0,0],[1,1],[0,1]],[0,0],[1,1]));
 assert.ok(!sight([[0,0],[2,0]],[0,0],[2,0]));
 for(const target of guards)assert.equal(sight(floor,[19,11],target.at),sight(floor,target.at,[19,11]));
});

test('darkness and alternative coal radii use independent sight, hiding and warning',()=>{
 const x=find(t=>!t.found.length);
 assert.equal(x.view.seen.length,2);
 const wide=survey({...setup,seed:1,stealth:20,mode:'warm'});
 assert.equal(wide.view.seen.length,3);
 const blind=survey({...setup,stealth:20,mode:'blind'});
 assert.deepEqual(blind.view.seen,[]);
 const denied=survey({...setup,stealth:20,mode:'blind',warning:true,perception:50});
 assert.deepEqual(denied.view.seen,[]);
 const blank=survey({...setup,mode:'listen'});
 assert.equal(blank.hide,null);assert.equal(blank.found.length+blank.view.seen.length,0);
});
test('failing to hide behind cover does not reveal or count the enemy post',()=>{
 const first=find(t=>t.hide<15);
 assert.equal(first.route,'contact');
 assert.deepEqual(first.view.seen,[]);
 assert.deepEqual(first.found,['Klarg','guard-b']);
 const alone=survey({...setup,guards:guards.slice(1,2),mode:'blind',stealth:-15});
 assert.equal(alone.found.length,0);
});
test('only aware sentries actively search and a successful check can be beaten',()=>{
 const x=find(v=>v.hide>=15&&v.found.length,{cues:{aware:['Klarg'],traces:[]}});
 assert.deepEqual(x.found,['Klarg']);
 assert.deepEqual(x.checks.map(z=>z.dice.length),[2,0,0]);
 assert.equal(x.view.seen.length,0);
});
test('the same audible signal can support withdrawal without revealing a square',()=>{
 const cue={aware:['Ripper'],traces:[{id:'Ripper',heard:true}]};
 const x=survey({...setup,cues:cue,perception:20,mode:'listen'});
 assert.ok(x.view.growl&&x.withdraw);assert.equal(x.route,'back');assert.deepEqual(x.view.seen,[]);
 for(const state of [{mode:'silent'},{guards:[]},{perception:-12},{cues:{aware:[],traces:[]}}]){
  const z=survey({...setup,cues:cue,mode:'listen',...state});
  assert.ok(!z.view.growl);
 }
});
test('choice consumes public facts, never the future outcome or a secret DC',()=>{
 const no={members,growl:false,seen:[]};
 assert.ok(!decide({...no,ambush:true,passed:false,roll:2,wouldDie:true}));
 assert.ok(decide({...no,seen:[{waiting:true}]}));
 assert.ok(!decide({...no,members:members.map(m=>({...m,aid:true})),growl:true}));
 assert.ok(!decide({...no,growl:true},'press'));
 assert.ok(decide(no,'careful'));
});
test('armor modifies the observer only; the extra die is separately addressed',()=>{
 const no=survey(setup), mail=survey({...setup,mail:true});
 assert.equal(no.rawHide[0],mail.rawHide[0]);assert.equal(mail.rawHide.length,2);
 assert.equal(mail.hide,Math.min(...mail.rawHide)+7);
 assert.equal(no.listen,mail.listen);
 assert.deepEqual(no.sightDice,mail.sightDice);
 assert.deepEqual(survey({...setup,grid:'alternating'}).rawHide,no.rawHide);
});
