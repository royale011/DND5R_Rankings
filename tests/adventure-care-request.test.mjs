import test from 'node:test';
import assert from 'node:assert/strict';
import {askForCare,answerCare,chooseBearer,resumeWithAid,choosePatient,dose} from '../strength/adventure/care_request.mjs';
import {covers,candidates,toVertex} from '../strength/adventure/triboar_templates.mjs';

const facts={audience:true,sharedLanguage:true,activeDeal:true,able:true,asked:false,available:false,knownAid:null};
test('开口求助只看当事人知道的事',()=>{
  assert.equal(askForCare(facts),'care');
  assert.equal(askForCare({...facts,knownAid:'shown'}),'named');
  for(const k of ['audience','sharedLanguage','activeDeal','able','asked','available'])
    assert.equal(askForCare({...facts,[k]:!facts[k]}),null);
  for(const k of ['inventory','answer','hp','Yeemik','score','initiative','stock'])
    assert.throws(()=>askForCare({...facts,[k]:true}));
});
test('得知、同意、愿意当场治疗与真正交付分开',()=>{
  const p={request:'care',terms:'continue',stock:true,consent:'offer',seed:3311,by:'warlock',bonus:5};
  for(const [consent,reply] of [['decline','no'],['show','shown'],['local','treat-here'],['offer','take']]){
    assert.deepEqual(answerCare({...p,consent}),{reply,dice:[]});
    assert.equal(answerCare({...p,consent,stock:false}).reply,'no');
    assert.equal(answerCare({...p,consent,terms:'hold'}).reply,'no');
  }
  for(const missing of [true,false])for(const held of [true,false]){
    assert.equal(resumeWithAid({word:'continue',missing,held,spell:false}),!missing||held);
    assert.equal(resumeWithAid({word:'hold',missing,held,spell:true}),false);
  }
});
test('影响动作的态度只改变所需检定，保持同一粒第一骰',()=>{
  const q={request:'care',stock:true,terms:'continue',seed:960024,by:'warlock',bonus:5};
  const a=answerCare({...q,consent:'hostile'}),b=answerCare({...q,consent:'indifferent'});
  assert.deepEqual(b.dice,a.dice.slice(0,1));
  assert.equal(a.total,Math.min(...a.dice)+5);
  assert.equal(b.total,b.dice[0]+5);
  assert.equal(a.reply,a.total>=15?'take':'no');
  assert.ok(dose(q.seed).length===2&&dose(q.seed).every(z=>z>=1&&z<=4));
});
test('选择携带者用实际队列，不能挪用队友的附赠动作',()=>{
  assert.equal(chooseBearer(['x','y','z'],'second'),'y');
  assert.equal(chooseBearer(['x'],'second'),'x');
  assert.throws(()=>chooseBearer(['x','x'],'last'));
  const unit={who:'rogue',known:true,distance:5,down:true,dead:false};
  const q={carrier:'wizard',reach:[unit],hands:true,bonus:true,used:false,ownHP:5,maxHP:10,policy:'rescue'};
  assert.equal(choosePatient(q),'rogue');
  for(const patch of [{hands:false},{bonus:false},{used:true},{policy:'keep'},{reach:[{...unit,known:false}]},{reach:[{...unit,distance:10}]},{reach:[{...unit,dead:true}]}])
    assert.equal(choosePatient({...q,...patch}),null);
  assert.equal(choosePatient({...q,reach:[],policy:'early'}),'wizard');
});
test('火球的圆形与立方体按覆盖的格子判断',()=>{
  const x={kind:'fire',centre:[2.5,2.5]},y={kind:'pattern',centre:[2.5,2.5]};
  const at=(x,y,width=5)=>({xy:[x,y],width});
  assert.ok(covers(x,at(20,10)));
  assert.ok(!covers(x,at(20,15)));
  assert.ok(covers(x,at(20,15,15)));
  assert.ok(!covers(y,at(20,10)));
  assert.ok(covers(y,at(15,15)));
  assert.equal(toVertex([0,0],[7.5,7.5],'square'),10);
  assert.equal(toVertex([0,0],[7.5,7.5],'alternating'),15);
});
test('模板需有施法线，不能选择会波及已知居民的落点',()=>{
  const u={id:'a',kind:'Fire Giant',xy:[0,0],width:15};
  const q={origin:[10,10],kind:'pattern',foes:[u],allies:[],tents:[],mode:'square',line:()=>true};
  assert.ok(candidates(q).best);
  assert.equal(candidates({...q,line:()=>false}).best,null);
  assert.equal(candidates({...q,allies:[{...u,id:'town'}]}).best,null);
  assert.equal(candidates({...q,kind:'fire'}).best,null);
  assert.deepEqual(candidates({...q,foes:[{...u,hp:1,save:99,score:1}]}),candidates(q));
});
