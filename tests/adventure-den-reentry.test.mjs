import assert from 'node:assert/strict';
import {test} from 'node:test';
import {leaveFork,judgment,feedback,tryAgain,reviewMidway} from '../strength/adventure/den_reentry_policy.mjs';

const ready={accepted:true,alreadyPaid:true,capable:4,restHere:true,march:0,deadline:259200,now:158400};
const den={leader:true,prisoner:true,standing:4,fit:4,earlierLosses:2,aim:true,report:'none',proof:false};
test('岔路口只按实际休整和已交货的事实决定',()=>{
  assert.equal(leaveFork(ready),true);
  for(const patch of [{accepted:false},{alreadyPaid:false},{capable:3},{march:6000},{restHere:false},{now:259200-26400}]){
    assert.equal(leaveFork({...ready,...patch}),false);
  }
});
test('知道交战、来报、听懂和赶上分别核对',()=>{
  const q={from:'guard',message:'aborted',arrived:120,understood:true,at:120};
  assert.equal(feedback(q),'eyewitness');
  assert.equal(feedback({...q,from:'participant'}),'visitor');
  assert.equal(feedback({...q,message:'clash'}),'noise');
  for(const patch of [{arrived:121},{arrived:null},{understood:false},{from:'referee'},{message:'nothing'}]){
    assert.equal(feedback({...q,...patch}),'none');
  }
});
test('叶米克不用克拉格的记忆，也看不到角色卡',()=>{
  const hurt={...den,fit:2};
  assert.equal(judgment({...hurt,heardByKlarg:true,arcaneSlots:0,score:0,hp:1}),'continue');
  assert.equal(judgment({...hurt,report:'noise'}),'continue');
  assert.equal(judgment({...hurt,report:'visitor'}),'hesitant');
  assert.equal(judgment({...den,report:'eyewitness'}),'continue');
  assert.equal(judgment({...den,fit:3,report:'eyewitness',injury:true}),'hesitant');
  assert.equal(judgment({...den,fit:0}),'hold');
  assert.equal(judgment({...den,proof:true,fit:0}),'ransom');
  assert.equal(judgment({...den,prisoner:false,proof:true}),'absent');
  assert.throws(()=>judgment({...den,report:'all-knowing'}));
});
test('对方肯再谈不能替队伍决定进攻',()=>{
  const q={word:'continue',people:4,fit:4,healer:true,seconds:90000,route:'stairs'};
  assert.equal(tryAgain(q),'stairs');
  assert.equal(tryAgain({...q,word:'unasked'}),'shaft');
  assert.equal(tryAgain({...q,people:2,fit:2}),'home');
  assert.equal(tryAgain({...q,seconds:20400}),'home');
  assert.equal(tryAgain({...q,healer:false,fit:2}),'home');
  assert.equal(tryAgain({...q,fit:2}),'stairs');
});
test('双池洞后只用实际能动的人、可用治疗和已查清的退路',()=>{
  const x={people:4,fit:2,healer:false,seconds:92000,exitOpen:true};
  assert.equal(reviewMidway(x),'leave');
  assert.equal(reviewMidway({...x,exitOpen:false}),'check');
  assert.equal(reviewMidway({...x,healer:true}),'press');
  assert.equal(reviewMidway({...x,fit:3}),'press');
  assert.equal(reviewMidway({...x,fit:1,healer:true}),'leave');
});
