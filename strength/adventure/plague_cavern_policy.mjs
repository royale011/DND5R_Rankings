// Example itinerary, not a calibrated policy: select from observations and
// actual current prices; no dice overrides, actor rewrites or synthetic credit.
import {runLogisticsReference} from './plague_policy.mjs';
const W='Wizard', C='Cleric', L='Warlock', R='Rogue', S='Thunderwing', X='Xanthoria';
const team=[W,C,L,R], guards=['behir-west','behir-east'];
const need=(x,m)=>{if(!x)throw Error(m);};
const state=(h,id)=>h.publicView(id).own.state;
const able=(h,id)=>!state(h,id).incapacitated;
const seen=(h,id,target)=>h.publicView(id).visibleBodies.find(x=>x.id===target);
const pos=(h,id)=>h.publicView(id).position;
const range=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
export function task(h,id,task,args={}){
  h.settle(id);return h.act(id,{adapterId:'cavern:task',task,...args});
}
export function walk(h,id,to,args={}){
  h.settle(id);return h.act(id,{adapterId:'plague:walk',to,...args});
}
function groupWalk(h,ids,to){
  for(const id of ids)h.settle(id);
  const a=ids.map(id=>h.start(id,{adapterId:'plague:walk',to,...(id===R?{withSprite:S}:{})}));
  h.session.advanceTo(Math.max(...a.map(t=>t.due)));
}
function cast(h,id,spell,params,options={},adapterId='cavern:cast'){
  const m=h.party.actors.find(x=>x.id===id), request=h.claim(id,spell,options);
  const available=m.io.enumerate({actorId:id,claim:request},m.io.snapshot());
  if(!available.length)return false;
  const {route,rank,grantId}=available[0].cost;
  const d={adapterId,spell,route,rank,grantId,...params};
  if(!h.session.quotes(id,d).length)return false;
  return h.act(id,d,{turn:false}).status==='completion';
}
export function reachCavern(h,logistics){
  runLogisticsReference(h,logistics);
  const trips=team.map(id=>h.start(id,{adapterId:'plague:travel',to:'cave',pace:'normal'}));
  h.session.advanceTo(Math.max(...trips.map(x=>x.due)));
  task(h,R,'welcome');
}
export function extractInvestigators(h,count=2){
  for(const target of ['investigator-a','investigator-b'].slice(0,count)){
    const id=target.endsWith('a')?R:C;
    walk(h,id,'junction');task(h,id,'release',{target});walk(h,id,'cave',{escort:target});
    walk(h,id,'out-of-contact',{escort:target});walk(h,id,'cave');
  }
}
function healing(h){
  const from=pos(h,C), injured=team.filter(t=>{
    const p=pos(h,t),s=state(h,t);return p.zone===from.zone&&range(p.point,from.point)<=60&&!s.dead&&s.hp/s.maxHp<0.45;
  }).sort((a,b)=>state(h,a).hp/state(h,a).maxHp-state(h,b).hp/state(h,b).maxHp);
  if(!injured.length)return false;
  return cast(h,C,'Heal',{target:injured[0]}, {},'plague:cast')||
    cast(h,C,'Healing Word',{target:injured[0]}, {rank:4},'plague:cast');
}
function fireCenter(h,id,targets){
  const allies=team.map(t=>pos(h,t)).filter(p=>p.zone===pos(h,id).zone).map(p=>p.point);
  const midpoint=targets[0].point.map((v,i)=>(v+targets[1].point[i])/2);
  for(const dx of [15,20,10,0,-10,-15])for(const dy of [0,10,-10,15,-15]){
    const p=[midpoint[0]+dx,midpoint[1]+dy];
    if(targets.every(t=>range(t.point,p)<=20)&&allies.every(a=>range(a,p)>20))return p;
  }
  return null;
}
function fight(h,enemies){
  const targets=id=>enemies.map(t=>seen(h,id,t)).filter(x=>x&&!x.dead);
  for(let rounds=0;rounds<34;rounds++){
    if(!team.some(id=>able(h,id)&&targets(id).length))return;
    for(const id of team)h.settle(id);
    // Open the windows together, then spend the cleric's action before other
    // action points so an actual revive-by-healing can restore a teammate.
    for(const id of team)if(able(h,id))h.ownTurn(id);
    if(able(h,C)&&targets(C).length&&!healing(h))cast(h,C,'Sacred Flame',{target:targets(C)[0].id},{route:'cantrip'});
    if(able(h,W)&&targets(W).length){
      const options=targets(W), p=options.length===2?fireCenter(h,W,options):null;
      const burst=p&&[5,4,3,6,7,8].some(rank=>cast(h,W,'Fireball',{point:p},{rank}));
      if(!burst){
        const ranks=enemies.length===2?[5,4,3,2,1,6,7,8]:[8,7,6,5,4,3,2,1];
        ranks.some(rank=>cast(h,W,'Magic Missile',{target:options[0].id},{rank}));
      }
    }
    if(able(h,L)&&targets(L).length){if(!h.session.currentTurn(L))h.ownTurn(L);cast(h,L,'Eldritch Blast',{target:targets(L)[0].id},{route:'cantrip'});}
    if(able(h,R)&&targets(R).length){if(!h.session.currentTurn(R))h.ownTurn(R);h.act(R,{adapterId:'cavern:task',task:'dodge'},{turn:false});}
  }
  throw Error('reference stopped after 34 played rounds; no victory assumed');
}
function acquireMemento(h){
  for(let n=0;n<4;n++){
    h.settle(L);h.ownTurn(L);
    if(!cast(h,L,'Fire Bolt',{target:'L7 yellow mold'},{route:'cantrip'}))break;
    if(h.records.at(-1)?.kind==='cavern:yellow-mold-destroyed')break;
  }
  // Warlock takes it; the favored person keeps both hands free.
  walk(h,L,'kitchen');task(h,L,'search-kitchen');h.settle(L);
  h.act(L,{adapterId:'inventory:take',itemId:'recipe-book'});walk(h,L,'junction');
}
export function confrontXanthoria(h,{memento=false}={}){
  groupWalk(h,team,'junction');task(h,R,'comfort');
  if(memento)acquireMemento(h);
  groupWalk(h,team,'cove');fight(h,guards);
  for(const id of team)need(able(h,id),'reference cannot march an incapacitated party member');
  for(const id of team)h.settle(id);
  // A real short rest after L9, with the original Hit Dice, pact slots and
  // recovery. This also gives a collapsed sprite time to recover.
  for(const id of team)h.party.rests.begin(id,'short');
  h.session.advanceTo(h.session.now+3600);
  for(const id of team){const end=h.party.rests.finish(id);need(end.status==='finished','short rest interrupted');h.party.rests.apply(end.recovery);}
  groupWalk(h,team,'grove-door');groupWalk(h,team,'grove');
  if(memento)task(h,L,'show-book');
  fight(h,[X]);task(h,R,'read-pages');
}
export function decideCure(h,plea='forest-promise'){
  const commitment={'forest-promise':'rid-forest-of-undead','bunny-promise':'raise-Bunny Blossom'}[plea];
  if(plea==='destroy-notes'){
    for(let n=0;n<8;n++){
      h.settle(L);h.ownTurn(L);cast(h,L,'Fire Bolt',{target:'lichen-pages'},{route:'cantrip'});
      if(h.records.at(-1)?.kind==='cavern:pages-destroyed')break;
    }
  }
  task(h,R,'ask',{plea,...(commitment?{commitment}:{})});
  if(plea!=='demand')task(h,R,'open-hands');
}
export function runCavernReference(h,{plea='forest-promise',extract=2,logistics,memento=false}={}){
  reachCavern(h,logistics);extractInvestigators(h,extract);confrontXanthoria(h,{memento});decideCure(h,plea);
  return h.report();
}
