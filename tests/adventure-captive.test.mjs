import {test} from 'node:test';
import assert from 'node:assert/strict';
import {settings, mercy, tactic, ask} from '../strength/adventure/captive_rules.mjs';

const ordinary=settings({rule:'melee',choice:'stay',flight:'living',talk:'hostile',wake:180,path:'traps'});
const staff={witness:true,secured:false,role:'rogue',blade:true,near:false,bloodied:true,safe:true,strength:-1};

test('The hit must be a qualifying melee finisher',()=>{
  for(const name of ['Rapier','Ref Dagger']){
    assert.equal(mercy('melee',name,7,7),true);
    assert.equal(mercy('blunt',name,7,12),false);
    assert.equal(mercy('melee',name,7,6),false);
    assert.equal(mercy('melee',name,0,6),false);
  }
  for(const name of ['Magic Missile','Eldritch Blast','Shortbow','Ref Shortbow','Sacred Flame','Ray of Frost'])
    assert.equal(mercy('melee',name,2,9),false);
  assert.equal(mercy('blunt','Unarmed Strike',1,0),false);
  assert.equal(mercy('blunt','Unarmed Strike',2,2),true);
  assert.equal(mercy('blunt','Pommel',2,2),true);
});

test('No hindsight, free gear or second captive',()=>{
  const adapt={...ordinary,rule:'blunt',choice:'adapt'};
  assert.equal(tactic(ordinary,staff),null);
  assert.equal(tactic({...ordinary,choice:'approach'},staff),'approach');
  for(const field of ['witness','safe','blade','bloodied','secured'])
    assert.equal(tactic(adapt,{...staff,[field]:!staff[field]}),null);
  assert.equal(tactic(adapt,staff),'Pommel');
  assert.equal(tactic(adapt,{...staff,role:'ref',strength:1}),'Unarmed Strike');
  assert.throws(()=>settings({...ordinary,rule:'automatic'}));
});

test('Help and Guidance expire on their own clocks',()=>{
  const log=[];
  const roll=(n,request,k)=>{log.push([n,request,k]);return {first:14,second:6,guidance:4}[k];};
  const f={roll,neutral:false,request:'location',at:15,mod:5,helper:'rogue',expires:21,spell:{until:75}};
  assert.equal(ask(f).total,23);
  assert.deepEqual(log,[[20,'location','first'],[4,'location','guidance']]);
  const late=ask({...f,request:'escort',at:21});
  assert.equal(late.helper,null);
  assert.equal(late.total,15);
  assert.equal(late.passed,true);
  assert.equal(ask({...f,at:75}).passed,false);
  assert.equal(ask({...f,neutral:true}).edge,1);
});

test('Exact conditional DC 15 check with +5, not a rate of player behavior',()=>{
  for(const [helper,spell,wins] of [[null,null,484],['cleric',null,880],['cleric',{until:60},1080]]){
    let count=0;
    for(let a=1;a<=20;a++)for(let b=1;b<=20;b++)for(let c=1;c<=4;c++){
      const roll=(n,key,k)=>({first:a,second:b,guidance:c})[k];
      count+=Number(ask({request:'location',mod:5,helper,at:0,expires:6,spell,neutral:false,roll}).passed);
    }
    assert.equal(count,wins);
  }
});
