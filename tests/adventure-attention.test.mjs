import {test} from 'node:test';
import assert from 'node:assert/strict';
import {chooseTarget} from '../strength/adventure/target_draw.mjs';
import {visibleThreats} from '../strength/adventure/ritual_attention.mjs';
import {face} from '../strength/adventure/outpost_gate.mjs';

const key=['4E',20,'R3','Vecna',1,'fate'];
const pc=(id,feet,item)=>({id,feet,rod:item==='rod',chime:item==='chime'});
const objects=[pc('p',10,'rod'),pc('q',10,'chime')];
function situation(mode='observe'){
  const log=[];
  const referee=visibleThreats(5,mode,(kind,e)=>log.push({kind,...e}));
  return {
    seen:referee.witness,
    select:(figures=objects,part='fate',left=30,last=null)=>{
      referee.decide(1,part,figures,left,last);return log.at(-1);
    }
  };
}

test('rank before dice, canonical candidates independent of arrival order',()=>{
  const options=['right','left','outside'].map(id=>({id,rank:[0,id==='outside'?3:1]}));
  const found=new Set();
  for(let seed=1;seed<=128;seed++){
    const a=chooseTarget(seed,key,options);
    assert.deepEqual(a,chooseTarget(seed,key,[...options].reverse()));
    assert.equal(a.die,face(seed,2,'target-tie',...key));
    assert.deepEqual(a.candidates,['left','right']);
    found.add(a.target);
  }
  assert.equal(found.size,2);
  assert.equal(chooseTarget(1,key,options.slice(1)).die,null);
  assert.equal(chooseTarget(1,key,[]).target,null);
  assert.throws(()=>chooseTarget(1,key,[options[0],options[0]]));
});

test('an unrelated decision consumes no attack roll or future tie',()=>{
  const a=situation();
  const first=a.select();
  a.select(objects,'blade1');
  assert.deepEqual(a.select(),first);
  assert.equal(a.select(objects,'blade0').die,face(5,2,'target-tie','4E',20,'R3','Vecna',1,'blade0'));
});

test('recognition alone does not supply a use or a hidden condition',()=>{
  const unknown=situation().select();
  const known=situation('names').select();
  assert.deepEqual(known.choices.map(x=>x.recognized),['rod','chime']);
  assert.equal(known.target,unknown.target);
  assert.equal(known.die,unknown.die);
  assert.deepEqual(known.candidates,['p','q']);
  assert.equal(situation('rod').select().target,'p');
  assert.equal(situation('chime').select().target,'q');
});

test('the briefed enemy cannot target the concealed item or leave melee for free',()=>{
  const s=situation('both');
  assert.equal(s.select([pc('near',5)]).target,'near');
  const figures=[pc('near',5),pc('far',20,'chime')];
  assert.equal(s.select(figures).target,'far');
  assert.equal(s.select(figures,'blade0').target,'near');
  assert.equal(s.select([pc('far',20,'chime')],'blade1',10).target,null);
  assert.equal(s.select([pc('far',20,'chime')],'blade1',15).target,'far');
});

test('cast alone breaks a close tie, confirmed damage changes the decision',()=>{
  const s=situation(),near=[pc('p',5,'rod'),pc('q',10,'chime')];
  s.seen('q','cast');
  assert.equal(s.select().target,'q');
  assert.equal(s.select(near).target,'p');
  s.seen('q','harm');
  assert.equal(s.select(near).target,'q');
  s.seen('p','swing');
  assert.equal(s.select().target,'q');
  s.seen('p','impact');
  assert.equal(s.select().target,'p');
  assert.equal(s.select([pc('q',5,'chime')],'blade1',0,'p').target,'q');
});

test('room knowledge, movement and focus only act on legal candidates',()=>{
  const s=situation();
  assert.equal(s.select([]).target,null);
  assert.equal(s.select([pc('outside',125)]).target,null);
  assert.equal(s.select(objects,'blade1',5,'p').target,'p');
  assert.equal(s.select(objects,'blade1',5,'p').die,null);
  assert.equal(s.select(objects,'blade1',5,'x').candidates.length,2);
});
