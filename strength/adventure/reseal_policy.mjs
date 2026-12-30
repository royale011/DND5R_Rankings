// Example controller. It acts on the seats' observations and legal declarations,
// not the authority's roll stream, NPC HP, agenda or objective verifier.
import {pathToFileURL} from 'node:url';
import {openReseal} from './reseal.mjs';

const roster=['Fighter','Rogue','Cleric','Wizard'];
export function perform(scene,id,adapterId,args={}){
  const seat=scene.seat(id),run=seat.start(seat.quote({adapterId,...args}));
  scene.advance(run.due);
  return run;
}
export function walkTogether(scene,to,members=roster){
  const trips=[];
  for(const id of members){
    const seat=scene.seat(id);
    if(!seat.view().visible.exits.includes(to))throw Error(`${id} has no observed path to ${to}`);
    trips.push(seat.start(seat.quote({adapterId:'walk',to})).due);
  }
  scene.advance(Math.max(...trips));
}
export function prepareCollapse(scene,{evacuate=true}={}){
  for(const zone of ['X1','X2']){
    walkTogether(scene,zone,['Fighter']);
    const seat=scene.seat('Fighter');
    while(!seat.view().own.state.incapacitated&&seat.view().visible.anchors.length)
      perform(scene,'Fighter','cut-anchor',{anchor:seat.view().visible.anchors[0]});
  }
  if(evacuate){walkTogether(scene,'X1',['Fighter']);walkTogether(scene,'Approach',['Fighter']);}
}
export function enterPrison(scene,{from='Approach',dispel=false}={}){
  for(const to of from==='Beach'?['Y7-door']:['Beach','Y7-door'])walkTogether(scene,to);
  if(!scene.seat('Fighter').view().visible.openDoor){
    if(dispel)perform(scene,'Cleric','dispel-glyph');
    perform(scene,'Fighter','open-Y7');
  }
  walkTogether(scene,'Y7');
}
export function opposeKas(scene,{seconds=180}={}){
  for(let n=0;n<seconds;n++){
    const views=roster.map(id=>scene.seat(id).view());
    const actor=views.find(o=>o.visible.ownTurn&&o.visible.engaged&&!o.own.state.incapacitated);
    const target=actor?.visible.target;
    if(views.some(o=>o.facts.some(f=>f.predicate==='ritual-location')))return;
    if(!views.some(o=>o.visible.engaged))return;
    if(target&&target.appearance!=='near destruction'){
      const id=actor.actorId,weak=target.appearance==='badly wounded',state=actor.own.state;
      if(id==='Fighter'||id==='Rogue'){
        if(id==='Fighter'&&state.resources.wind>0&&state.maxHp-state.hp>=25)perform(scene,id,'second-wind');
        if(target.range<=5)perform(scene,id,'strike-Kas',{count:id==='Fighter'&&!weak?3:1});
      }else if(id==='Wizard'){
        const rank=(weak?[1]:[9,8,7,6,5,4,3,2,1]).find(r=>state.slots[r-1]>0);
        if(rank)perform(scene,id,'cast-missile',{rank});
        else perform(scene,id,'cast-missile',{rank:1,route:'mastery'});
      }else{
        const injured=actor.visible.allies.filter(a=>a.appearance!=='standing');
        const ranks=[6,7,8].filter(r=>state.slots[r-1]>0);
        if(state.slots[8]&&(injured.length>=2||!ranks.length&&injured.length)){
          perform(scene,id,'cast-mass-heal',{shares:Object.fromEntries(injured.map(a=>[a.id,175]))});
        }else if(injured.length&&ranks.length){
          perform(scene,id,'cast-heal',{rank:ranks[0],target:(injured.find(a=>a.appearance==='down')??injured[0]).id});
        }
      }
    }
    scene.advance(scene.now()+1);
  }
}
export function runReseal({route='tower',seed=1,noHearing=[]}={}){
  if(!['tower','redoubt'].includes(route))throw Error('supported demonstrations: tower, redoubt');
  const scene=openReseal({seed,noHearing});
  // In the tower demonstration, the map's visible fortifications suffice;
  // in the redoubt example the guide's shared directions are needed.
  if(!noHearing.includes('Rogue'))perform(scene,'Rogue','ask-Vaeve');
  const rests=roster.map(id=>{
    const seat=scene.seat(id);return seat.start(seat.quote({adapterId:'short-rest'}));
  });
  scene.advance(rests[0].due);
  walkTogether(scene,'Approach');
  if(route==='redoubt'){
    for(const to of ['Beach','F2'])walkTogether(scene,to);
    perform(scene,'Rogue','inspect-vents');walkTogether(scene,'F3');
  }else{
    prepareCollapse(scene);
    scene.advance(scene.now()+60);
    enterPrison(scene,{dispel:true});
    const seat=scene.seat('Fighter');
    for(let i=0;i<3&&seat.view().visible.portal==='wedged open'&&!seat.view().own.state.incapacitated;i++)
      perform(scene,'Fighter','pull-rod',{tacticalMind:true});
    if(seat.view().visible.portal==='closed'){
      const rest=seat.start(seat.quote({adapterId:'short-rest'}));
      // Observe the room during the rest. The Session, not the policy, decides
      // whether Kas rolls initiative before the hour runs down.
      for(let i=0;i<=3600&&!roster.some(id=>scene.seat(id).view().visible.target)&&scene.now()<rest.due;i++)
        scene.advance(scene.now()+1);
    }
  }
  opposeKas(scene);
  return scene;
}

if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
  const scene=runReseal({route:process.argv[2]??'tower',seed:Number(process.argv[3]??1)});
  scene.finish();
  const {objectives,now,prison,Kas,rests,notes,unbound}=scene.report();
  console.log(JSON.stringify({now,prison,Kas,objectives,completedRests:rests.filter(x=>x.type==='recovery-applied').length,
    path:notes.filter(x=>['Vaeve-briefed','tower-falling','Kas-arrived','check','Kas-spoke'].includes(x.kind)),unbound},null,2));
}
