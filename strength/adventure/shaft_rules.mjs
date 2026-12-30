// Knowledge boundary. Leave the check at the climb or the listener, never
// pass a future arrival, later injury, enemy position or Die to the leader.
import assert from 'node:assert/strict';
import {face} from './outpost_gate.mjs';
import {climb} from './crag_terms.mjs';

export function passage(seed,id,attempt,bonus){
  const die=face(seed,20,'crag-deal','shaft','up',id,attempt);
  const result=climb(die+bonus);
  return {who:id,direction:'up',die,bonus,result,attempt,
    damage:result==='fall'?face(seed,6,'crag-deal','fall','up',id,attempt):0};
}

export function pausePlan({intent,brace,signals,people,elapsed,lightLeft}){
  assert.ok(['hold','tandem','press'].includes(intent)&&['shelf','grip','none'].includes(brace));
  assert.ok(signals>=1&&signals<=people&&elapsed>=0);
  if(signals===people)return 'together';
  if(intent==='press')return 'advance';
  if(brace==='none')return 'no-stop';
  if(intent==='tandem'&&signals>=2)return 'pair';
  if(lightLeft<=360)return 'light';
  // One minute here is the declared patience of a climber holding on
  // without a ledge. It is not an Athletics DC or a rule for falling.
  if(brace==='grip'&&elapsed>=60)return 'time';
  return 'wait';
}

export function observe({seed,listen,noise,glow,contact,external=false}){
  assert.ok(['active','passive','ordinary','masked','pack'].includes(listen));
  const traces=[];
  // One coherent approach. Do not roll per six seconds of the ten-minute climb.
  for(const event of noise){
    assert.ok(event.when<=contact);
    if(listen==='masked'||event.kind==='soft'&&listen!=='ordinary')continue;
    const voices=listen==='pack'?['Ripper','Klarg','guard-a','guard-b']:['Ripper'];
    for(const id of voices){
      const keen=id==='Ripper',bonus=keen?3:id==='Klarg'?0:-1;
      const faces=listen==='passive'?[]:Array.from({length:keen?2:1},
        (_,j)=>face(seed,20,'shaft-hearing',event.kind,id,j));
      const value=faces.length?Math.max(...faces)+bonus:10+bonus+(keen?5:0);
      traces.push({id,kind:event.kind,when:event.when,faces,bonus,value,heard:value>=15});
    }
  }
  const heard=traces.filter(e=>e.heard),aware=new Set(heard.map(e=>e.id));
  const shared=heard.some(e=>contact-e.when>=6);
  // Through the chimney water muffles sound. A growl, shifting stones
  // or reflected light can prompt vigilance, not a confirmed ambush.
  const lit=glow!==null&&glow<contact;
  if(shared||lit||external)for(const id of ['Ripper','Klarg','guard-a','guard-b'])aware.add(id);
  return {traces,shared,lit,aware:[...aware].sort(),warned:external};
}

export function dropBudget(rank,depth,speed){
  assert.ok(Number.isInteger(rank)&&rank>=0&&rank<4&&depth>0&&depth<=30&&speed>=10);
  return {reserve:2*depth,elapsed:6*Math.max(1,Math.ceil(2*(30-depth)/speed))};
}
