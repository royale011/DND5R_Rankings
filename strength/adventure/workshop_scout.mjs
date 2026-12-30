// A pre-entry, source-qualified payment probe only. Never call enter()
// to turn a legal cast into an assumed bypass, sight line or extraction.
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
import assert from 'node:assert/strict';

const [folder,raw]=process.argv.slice(2);
const {openWorkshopExit}=await import(pathToFileURL(resolve(folder,'workshop_exit.mjs')));
const seats=['wizard','cleric','warlock','rogue'];
for(const {who,request,actors} of JSON.parse(raw)){
  const h=openWorkshopExit({entry:'outer-and-secret-door-reached',interrupts:'no-pending-hostile-reaction',
    seed:40130123,positions:{wizard:'13',cleric:'13',warlock:'13',rogue:'11c'},items:[]});
  const roster=h.party.actors;
  assert.deepEqual(roster.map(m=>m.id),seats);
  assert.equal(roster[1].identity,who);
  const costs=()=>roster.map(m=>[...m.actor.slots]);
  const data=roster.map(m=>{
    const {p}=m.actor;
    return {name:m.identity,mod:p.mod.Perception,floor:p.floor.Perception??1,adv:!!p.adv.Perception,
      speed:p.speed,ethereal:m.actor.prepared.has('Etherealness'),door:m.actor.prepared.has('Dimension Door')};
  });
  const start=costs(),payments=[];
  for(const [pos,tag,rank] of request){
    const id=seats[pos];
    h.begin(id);
    const find=h.player.view(id).attempts.find(d=>d.adapterId===tag&&d.rank===rank);
    if(find){
      const [ticket]=h.quotes(id,find);
      const action=h.commit(ticket);
      const {spell,slotRank,route,cast}=ticket.cost;
      payments.push({id,action,spell,slotRank,route,components:cast.components});
    }else payments.push({id,denied:true});
    h.end();
  }
  const result=h.result();
  const c=result.payments.map(e=>[e.actor,e.id,e.at,e.cost.slotRank]);
  console.log(JSON.stringify({who,request,actors,start,data,payments,paid:c,end:costs(),rankEligible:false}));
}
