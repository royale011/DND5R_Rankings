import assert from 'node:assert/strict';
import {test} from 'node:test';
import {call,respond,vacancy,audible,warn} from '../strength/adventure/mouth_commands.mjs';

const back={message:'back',clash:true,afterOrder:true,expired:false,visibleDown:false,seenReturn:false};
test('H8 交手的声音不能替代队友发出的指令',()=>{
  assert.equal(respond(back,'listen'),'lower');
  assert.equal(respond({...back,hit:true,hp:0,enemyOrder:[1,0],task:1},'listen'),'lower');
  assert.equal(respond(back,'noise'),'up');
  assert.equal(respond({...back,afterOrder:false},'noise'),'lower');
  assert.equal(respond({...back,message:null},'listen'),'look');
  assert.equal(respond({...back,message:null,clash:false},'listen'),'hold');
  assert.equal(respond({...back,message:'help'},'listen'),'up');
  assert.equal(respond({...back,message:'help'},'stay'),'up');
});
test('H8 已经目击变化、失约与听到一击分开',()=>{
  for(const value of ['expired','visibleDown'])assert.equal(respond({...back,[value]:true},'listen'),'check');
  assert.equal(respond({...back,expired:true,seenReturn:true},'listen'),'lower');
  assert.equal(respond({...back,seenReturn:true},'noise'),'lower');
  assert.equal(call({beside:2,fit:4,hasWord:true},'listen'),'back');
  assert.equal(call({beside:0,fit:4,hasWord:true,known:2},'listen'),'help');
  assert.equal(call({beside:0,fit:4,hasWord:true,known:1},'listen'),'up');
});
test('H8 同回合简短改口必须自己已经尝试下撤',()=>{
  const q={mode:'correct',top:true,result:'slow',order:'back'};
  assert.ok(warn(q));
  for(const no of [{top:false},{result:'fall'},{result:'move'},{mode:'listen'},{order:'help'}])assert.equal(warn({...q,...no}),false);
});
test('H8 一人听到不意味着全队听懂，井底要过察觉',()=>{
  assert.ok(audible(20,20,false,0));
  assert.equal(audible(25,20,false,23),false);
  assert.equal(audible(30,40,true,14),false);
  assert.ok(audible(30,40,true,15));
});
test('H8 有地方落脚才可换位，严格和高风险停位另算',()=>{
  const q={depth:0,budget:30,taken:[10,15,20],maximum:25};
  assert.equal(vacancy(q),0);
  assert.equal(vacancy({...q,allowEdge:true}),5);
  assert.equal(vacancy({...q,budget:60}),25);
  assert.equal(vacancy({...q,budget:60,narrow:true}),0);
  assert.equal(vacancy({...q,taken:[10,25]}),15);
  assert.equal(vacancy({...q,taken:[10,25],budget:15}),0);
  assert.equal(vacancy({depth:20,budget:20,taken:[25]}),30);
});
