// Example policy. Only currently offered actions and public observations are
// inputs. The authored route is a scenario plan, not a claim of optimal play.
import {openDoomvault} from './doomvault.mjs';
import {chooseOne,walkTo} from './doomvault_policy.mjs';
import {pathToFileURL} from 'node:url';
const party=['wizard','cleric','warlock','rogue'], others=['cleric','warlock','rogue','wizard'];
const scouts=['follow-lead','follow-partner'], key='rebel-key';
const is=(op,fields={})=>d=>d.adapterId===op&&Object.entries(fields).every(([k,v])=>d[k]===v);
const select=(p,id,op,fields)=>chooseOne(p,id,is(op,fields));
const where=(p,id)=>p.view(id).visible.at;
const moved=(p,id,op,fields,to)=>!!select(p,id,op,fields)&&where(p,id)===to;
const knowsZones=(v,key,...zones)=>v.facts.some(f=>f.subject===key&&f.predicate==='glyph-zones'&&zones.every(z=>f.value.includes(z)));
const heard=(v,who)=>v.facts.some(f=>f.subject===who&&f.predicate==='reportedClaim');

function march(p,path,group=party){
  for(let tries=0;tries<6;tries++){
    const moving=group.filter(id=>where(p,id)!==path.at(-1));
    if(!moving.length)return true;
    for(const id of moving)p.turn(id,v=>{
      const i=path.indexOf(v.visible.at);
      if(i<0||i===path.length-1)return null;
      return v.attempts.find(is('walk',{to:path[i+1]}))??v.attempts.find(is('dash'))??null;
    });
  }
  return group.every(id=>where(p,id)===path.at(-1));
}
function fight(p,{rounds=8,evade=[]}={}){
  const enemies=v=>v.visible.enemies.filter(g=>!g.down&&!evade.includes(g.id));
  const clear=()=>party.every(id=>!enemies(p.view(id)).length);
  for(let i=0;i<rounds&&!clear();i++){
    for(const id of party)p.turn(id,v=>{
      const a=v.attempts, seen=enemies(v);
      if(id==='cleric'){
        const wounded=v.visible.wounds[0];
        const healing=wounded&&a.find(is('cast-healing-word',{target:wounded,route:'slot',rank:2}));
        if(healing)return healing;
      }
      if(!seen.length)return null;
      const posts=[...new Set(seen.map(t=>t.at))].sort((x,y)=>seen.filter(t=>t.at===y).length-seen.filter(t=>t.at===x).length);
      const fire=posts[0]&&a.filter(d=>is('cast-fireball',{target:posts[0],route:'slot'})(d)&&d.rank<5&&
        seen.filter(g=>g.at===posts[0]).length>=2).sort((a,b)=>v.visible.area==='33'?b.rank-a.rank:a.rank-b.rank)[0];
      if(fire)return fire;
      for(const op of ['cast-eldritch-blast','cast-sacred-flame','cast-magic-missile','2e-unarmed']){
        for(const t of seen){const d=a.find(d=>is(op,{target:t.id})(d)&&(op!=='cast-magic-missile'||d.rank<=2));if(d)return d;}
      }
      return a.find(is('2e-dodge'))??null;
    });
    if(!clear())p.waitRound();
  }
  return clear();
}
export function enterOutpost(p){
  if(!select(p,'wizard','interview',{target:'syranna'})||!select(p,'wizard','take',{item:key})||
     !p.view('wizard').visible.held.includes(key))return 'briefing';
  for(const id of party)if(!moved(p,id,'entry-circle',{},'g33-rim'))return 'entry';
  return fight(p)?null:'outpost';
}
export function reachCourt(p,{linger=false}={}){
  const stopped=enterOutpost(p);if(stopped)return stopped;
  if(!march(p,['g33-rim','area33']))return 'outpost approach';
  if(linger){walkTo(p,'rogue','area34');p.waitRound();p.waitRound();}
  if(!march(p,['area33','area34','shard-middle','area35']))return 'shard cavern';
  // Neutralize the squad, not necessarily the Troll. The keyed white barrier
  // is a real way to leave the latter on the other side.
  if(!fight(p,{evade:['troll35']}))return 'barracks';
  for(const id of others){
    // Start all actors on the same round before a new guard response. The
    // holder stays at the rim through the three other actual crossings.
    p.turn(id,v=>v.attempts.find(is('walk',{to:'white35-rim'}))??null);
  }
  if(where(p,'wizard')!=='white35-rim'||!select(p,'wizard','apply-key',{gate:'white35/32',key}))return 'white gate permission';
  for(const id of others)if(!moved(p,id,'cross-white',{gate:'white35/32'},'white32-rim'))return 'white gate crossing';
  if(!march(p,['white32-rim','area32']))return 'courtyard approach';
  if(!fight(p,{rounds:4,evade:['evoker','apprentice-cell']}))return 'courtyard';
  if(!walkTo(p,'wizard','stone32')||!select(p,'wizard','contact-stone')||
     !knowsZones(p.view('wizard'),key,'Dread Legion Outpost','Hall of Necromancy')||!walkTo(p,'wizard','area32'))return 'contact';
  return null;
}
export function reachLaboratory(p,options={}){
  const stopped=reachCourt(p,options);if(stopped)return stopped;
  const missiles=(v,rank)=>v.attempts.find(d=>is('cast-magic-missile',{target:'phaia',rank,route:'slot'})(d));
  // Enter with the wizard's main action ready: movement and the opening cast
  // are in the same real turn. Don't wait on a third round for the bargain.
  p.turn('wizard',v=>{
    if(v.visible.at==='area32')return v.attempts.find(is('walk',{to:'area31'}))??null;
    if(v.visible.at==='area31'&&!options.waitForFlight)return missiles(v,5)??null;
    return null;
  });
  if(where(p,'wizard')!=='area31')return 'laboratory entry';
  if(!march(p,['area32','area31'],others.slice(0,3)))return 'laboratory companions';
  if(options.waitForFlight){
    p.waitRound();p.waitRound();p.waitRound();
    // Disappearance is observable here; where she went is not.
    return p.view('wizard').visible.people.some(g=>g.id==='phaia')?'Phaia still present':'Phaia no longer visible';
  }
  if(!p.view('wizard').visible.phaiaOffer)p.turn('wizard',v=>!v.visible.phaiaOffer?missiles(v,4)??missiles(v,3)??null:null);
  const v=p.view('wizard');
  const interview=v.visible.phaiaOffer&&v.attempts.find(is('interview',{target:'phaia'}));
  if(!interview)return 'Phaia did not bargain';
  // The six-second speech reservation does not need another attack turn.
  p.execute('wizard',interview);
  if(!heard(p.view('wizard'),'phaia'))return 'Phaia did not bargain';
  if(!select(p,'cleric','cast-healing-word',{target:'kelson',route:'slot',rank:1})||
     !select(p,'wizard','interview',{target:'kelson'})||!heard(p.view('wizard'),'kelson'))return 'Kelson';
  if(!march(p,['area31','g31-rim']))return 'black gate approach';
  return null;
}
const disabled=(p,id,gate)=>p.view(id).facts.some(f=>f.subject===gate&&f.predicate==='disrupted');
function disrupt(p,gate){
  select(p,'cleric','cast-dispel-magic',{target:gate,route:'slot',rank:3});
  for(let i=0;i<4&&!disabled(p,'wizard',gate);i++)if(!select(p,'wizard','disrupt',{gate}))break;
  return disabled(p,'wizard',gate);
}
function newConnection(p,id,gate,to){
  const portals=()=>p.view(id).visible.gates.find(g=>g.id===gate)?.portals??[];
  const before=new Set(portals().map(portal=>portal.id));
  if(!select(p,id,'open-black',{gate,to,key}))return null;
  return portals().find(portal=>!before.has(portal.id)&&portal.from===gate&&portal.to===to)?.id??null;
}
export function returnToOutpost(p){
  const portal=newConnection(p,'wizard','g31','g33');
  return !!portal&&others.every(id=>moved(p,id,'cross-black',{gate:'g31',portal},'g33-rim'));
}
export function deliverRoute(p){
  if(!moved(p,'wizard','return-gatehouse',{key},'gatehouse'))return 'return to gatehouse';
  if(!select(p,'wizard','give',{item:key,target:'follow-lead'})||
     !p.view('follow-lead').visible.held.includes(key))return 'handoff';
  select(p,'wizard','report',{to:'follow-lead'});
  if(!select(p,'follow-lead','interview',{target:'syranna'}))return 'follow-up briefing';
  for(const id of scouts)if(!moved(p,id,'entry-circle',{},'g33-rim'))return 'follow-up entry';
  const portal=newConnection(p,'follow-lead','g33','g31');
  if(!portal)return 'follow-up opening';
  for(const id of ['follow-partner','follow-lead'])if(!moved(p,id,'cross-black',{gate:'g33',portal},'g31-rim'))return 'follow-up crossing';
  return null;
}
export function playApproach(p,{firstNode=true,secondNode=true,deliver=true,...options}={}){
  const stopped=reachLaboratory(p,options);if(stopped)return {stopped};
  const failed=[];
  if(secondNode&&!disrupt(p,'g31'))failed.push('g31');
  if(!returnToOutpost(p))return {stopped:'return to outpost',failed};
  if(firstNode&&!disrupt(p,'g33'))failed.push('g33');
  return {stopped:deliver?deliverRoute(p):null,failed};
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
  const [seed='3',level='9']=process.argv.slice(2);
  const day=openDoomvault({approach:'full',seed:Number(seed),level:Number(level)});
  const run=playApproach(day.player),r=day.result();
  console.log(JSON.stringify({run,at:r.at,nodes:r.nodes,alerts:r.alerts,followUp:r.approachEvidence.receipt,
    diagnostic:r.localOutcome,coverage:r.coverage,positions:r.positions,history:r.history,checks:r.checks},null,2));
  if(run.stopped||run.failed?.length||!r.reusable)process.exitCode=1;
}
